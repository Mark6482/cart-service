from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import and_
from app.models import Cart, CartItem
from app.schemas import CartCreate
from decimal import Decimal
from typing import Optional, Dict, Any
from app.kafka.producer import event_producer


async def checkout_cart(db: AsyncSession, cart_id: int, delivery_address: Dict[str, Any], special_instructions: Optional[str] = None):
    """Оформление корзины - фиксация цен и отправка события"""
    cart = await get_cart_by_id(db, cart_id)
    if not cart:
        return None
    
    # Фиксируем цены (в реальной системе здесь была бы валидация с restaurant-service)
    fixed_price = cart.total_price
    
    # Подготавливаем данные для события
    cart_data = {
        "cart_id": cart_id,
        "user_id": cart.user_id,
        "restaurant_id": cart.restaurant_id,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "price": float(item.dish_price),
                "special_instructions": item.special_instructions
            }
            for item in cart.items
        ],
        "total_price": float(cart.total_price),
        "delivery_address": delivery_address,
        "special_instructions": special_instructions
    }
    
    # Отправляем событие оформления корзины
    await event_producer.send_cart_checked_out(cart_data)
    
    # Деактивируем корзину после оформления
    await deactivate_cart(db, cart_id)
    
    return {
        "cart_id": cart_id,
        "restaurant_id": cart.restaurant_id,
        "total_price": cart.total_price,
        "fixed_price": fixed_price,
        "items": cart.items,
        "is_valid": True,
        "message": "Cart checked out successfully"
    }


async def get_cart_by_user_or_session(db: AsyncSession, user_id: Optional[int] = None, session_id: Optional[str] = None):
    if user_id:
        result = await db.execute(
            select(Cart)
            .options(selectinload(Cart.items))
            .filter(and_(Cart.user_id == user_id, Cart.is_active == True))
        )
    elif session_id:
        result = await db.execute(
            select(Cart)
            .options(selectinload(Cart.items))
            .filter(and_(Cart.session_id == session_id, Cart.is_active == True))
        )
    else:
        return None
    return result.scalar_one_or_none()


async def create_cart(db: AsyncSession, cart: CartCreate):
    db_cart = Cart(**cart.dict())
    db.add(db_cart)
    await db.commit()
    await db.refresh(db_cart)
    return db_cart


async def get_cart_by_id(db: AsyncSession, cart_id: int):
    result = await db.execute(
        select(Cart)
        .options(selectinload(Cart.items))
        .filter(Cart.id == cart_id)
    )
    return result.scalar_one_or_none()


async def update_cart_total(db: AsyncSession, cart_id: int):
    cart = await get_cart_by_id(db, cart_id)
    if cart:
        total = Decimal('0')
        for item in cart.items:
            total += item.dish_price * item.quantity
        cart.total_price = total
        await db.commit()
        await db.refresh(cart)
    return cart


async def clear_cart(db: AsyncSession, cart_id: int):
    cart = await get_cart_by_id(db, cart_id)
    if cart:
        # Удаляем все элементы корзины
        for item in cart.items:
            await db.delete(item)
        cart.total_price = Decimal('0')
        await db.commit()
        await db.refresh(cart)
    return cart


async def deactivate_cart(db: AsyncSession, cart_id: int):
    cart = await get_cart_by_id(db, cart_id)
    if cart:
        cart.is_active = False
        await db.commit()
        await db.refresh(cart)
    return cart