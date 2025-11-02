from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_
from fastapi import HTTPException
from typing import Optional

from src.db.models.cart_item import CartItem
from src.db.models.cart import Cart
from src.schemas.cart_item import CartItemCreate, CartItemUpdate
from src.services.cart_service import CartService

class ItemService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_cart_item(self, item_id: int):
        result = await self.db.execute(
            select(CartItem).filter(CartItem.id == item_id)
        )
        return result.scalar_one_or_none()

    async def add_item_to_cart(self, cart_id: int, item: CartItemCreate, dish_name: str, dish_price: float):
        # Проверяем, есть ли уже такое блюдо в корзине
        result = await self.db.execute(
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
            await self.db.commit()
            await self.db.refresh(existing_item)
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
            self.db.add(db_item)
            await self.db.commit()
            await self.db.refresh(db_item)
        
        # Обновляем общую сумму корзины
        cart_service = CartService(self.db)
        await cart_service.update_cart_total(cart_id)
        
        return existing_item if existing_item else db_item

    async def update_cart_item(self, user_id: Optional[int], session_id: Optional[str], item_id: int, item_update: CartItemUpdate):
        cart_service = CartService(self.db)
        cart = await cart_service.get_cart_by_user_or_session(user_id, session_id)
        if not cart:
            raise HTTPException(status_code=404, detail="Cart not found")
        
        db_item = await self.get_cart_item(item_id)
        if not db_item or db_item.cart_id != cart.id:
            raise HTTPException(status_code=404, detail="Item not found in cart")
        
        update_data = item_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_item, field, value)
        
        await self.db.commit()
        await self.db.refresh(db_item)
        
        # Обновляем общую сумму корзины
        await cart_service.update_cart_total(cart.id)
        
        return await cart_service.get_cart_by_id(cart.id)

    async def remove_item_from_cart(self, user_id: Optional[int], session_id: Optional[str], item_id: int):
        cart_service = CartService(self.db)
        cart = await cart_service.get_cart_by_user_or_session(user_id, session_id)
        if not cart:
            raise HTTPException(status_code=404, detail="Cart not found")
        
        db_item = await self.get_cart_item(item_id)
        if not db_item or db_item.cart_id != cart.id:
            return False
        
        await self.db.delete(db_item)
        await self.db.commit()
        
        # Обновляем общую сумму корзины
        await cart_service.update_cart_total(cart.id)
        
        return True