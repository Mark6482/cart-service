from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from fastapi import HTTPException
from decimal import Decimal
from typing import Dict, Any

from src.db.models.dish import Dish
from src.db.session import AsyncSessionLocal

class DishService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_dish(self, dish_id: int, restaurant_id: int = None):
        """Получить блюдо по ID"""
        query = select(Dish).filter(Dish.id == dish_id, Dish.is_active == True)
        if restaurant_id:
            query = query.filter(Dish.restaurant_id == restaurant_id)
        
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_dish_info(self, dish_id: int, restaurant_id: int):
        """Получить информацию о блюде для корзины"""
        dish = await self.get_dish(dish_id, restaurant_id)
        
        if not dish:
            raise HTTPException(
                status_code=404, 
                detail=f"Dish {dish_id} not found in restaurant {restaurant_id}"
            )
        
        if not dish.is_available:
            raise HTTPException(
                status_code=400, 
                detail=f"Dish {dish.name} is not available"
            )
        
        return {
            "name": dish.name,
            "price": dish.price,
            "available": dish.is_available,
            "category_id": dish.category_id
        }

    async def create_or_update_dish(self, dish_data: Dict[str, Any]):
        """Создает или обновляет блюдо в локальной базе"""
        existing_dish = await self.get_dish(dish_data['id'])
        
        if existing_dish:
            # Обновляем существующее блюдо
            for key, value in dish_data.items():
                if hasattr(existing_dish, key):
                    setattr(existing_dish, key, value)
        else:
            # Создаем новое блюдо
            new_dish = Dish(**dish_data)
            self.db.add(new_dish)
        
        await self.db.commit()

    async def update_dish_availability(self, dish_id: int, restaurant_id: int, is_available: bool):
        """Обновляет доступность блюда"""
        dish = await self.get_dish(dish_id, restaurant_id)
        if dish:
            dish.is_available = is_available
            await self.db.commit()

    async def get_restaurant_dishes(self, restaurant_id: int):
        """Получает все блюда ресторана"""
        result = await self.db.execute(
            select(Dish).filter(
                Dish.restaurant_id == restaurant_id,
                Dish.is_active == True
            )
        )
        return result.scalars().all()

    async def validate_cart_items(self, cart):
        """
        Валидация всех блюд в корзине - проверяем актуальность цен и доступность
        """
        validation_errors = []
        fixed_price = Decimal('0')
        
        for item in cart.items:
            try:
                dish_info = await self.get_dish_info(item.dish_id, cart.restaurant_id)
                
                # Проверяем, не изменилась ли цена
                current_price = dish_info["price"]
                if current_price != item.dish_price:
                    validation_errors.append(
                        f"Цена на '{item.dish_name}' изменилась: было {item.dish_price}, стало {current_price}"
                    )
                
                fixed_price += current_price * item.quantity
                
            except HTTPException as e:
                validation_errors.append(f"Ошибка валидации блюда '{item.dish_name}': {e.detail}")
        
        return validation_errors, fixed_price