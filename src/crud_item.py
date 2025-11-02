from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_
from app.models import CartItem
from app.schemas import CartItemCreate, CartItemUpdate
from decimal import Decimal
from .crud_cart import update_cart_total


async def get_cart_item(db: AsyncSession, item_id: int):
    result = await db.execute(
        select(CartItem).filter(CartItem.id == item_id)
    )
    return result.scalar_one_or_none()


async def add_item_to_cart(db: AsyncSession, cart_id: int, item: CartItemCreate, dish_name: str, dish_price: Decimal):
    # Проверяем, есть ли уже такое блюдо в корзине
    result = await db.execute(
        select(CartItem).filter(
            and_(CartItem.cart_id == cart_id, CartItem.dish_id == item.dish_id)
        )
    )
    existing_item = result.scalar_one_or_none()
    
    if existing_item:
        # Обновляем количество существующего элемента
        existing_item.quantity += item.quantity
        if item.special_instructions:
            existing_item.special_instructions = item.special_instructions
        await db.commit()
        await db.refresh(existing_item)
        # Обновляем общую сумму корзины
        await update_cart_total(db, cart_id)
        return existing_item
    else:
        # Создаем новый элемент
        db_item = CartItem(
            cart_id=cart_id,
            dish_id=item.dish_id,
            dish_name=dish_name,
            dish_price=dish_price,
            quantity=item.quantity,
            special_instructions=item.special_instructions
        )
        db.add(db_item)
        await db.commit()
        await db.refresh(db_item)
        # Обновляем общую сумму корзины
        await update_cart_total(db, cart_id)
        return db_item


async def update_cart_item(db: AsyncSession, item_id: int, item_update: CartItemUpdate):
    db_item = await get_cart_item(db, item_id)
    if db_item:
        update_data = item_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_item, field, value)
        await db.commit()
        await db.refresh(db_item)
        # Обновляем общую сумму корзины
        await update_cart_total(db, db_item.cart_id)
    return db_item


async def remove_item_from_cart(db: AsyncSession, item_id: int):
    db_item = await get_cart_item(db, item_id)
    if db_item:
        cart_id = db_item.cart_id
        await db.delete(db_item)
        await db.commit()
        # Обновляем общую сумму корзины
        await update_cart_total(db, cart_id)
        return True
    return False