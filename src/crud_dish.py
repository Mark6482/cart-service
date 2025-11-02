from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models import Dish
from typing import Dict, Any

async def get_dish(db: AsyncSession, dish_id: int, restaurant_id: int = None):
    query = select(Dish).filter(Dish.id == dish_id, Dish.is_active == True)
    if restaurant_id:
        query = query.filter(Dish.restaurant_id == restaurant_id)
    
    result = await db.execute(query)
    return result.scalar_one_or_none()

async def create_or_update_dish(db: AsyncSession, dish_data: Dict[str, Any]):
    """Создает или обновляет блюдо в локальной базе"""
    existing_dish = await get_dish(db, dish_data['id'])
    
    if existing_dish:
        # Обновляем существующее блюдо
        for key, value in dish_data.items():
            if hasattr(existing_dish, key):
                setattr(existing_dish, key, value)
    else:
        # Создаем новое блюдо
        new_dish = Dish(**dish_data)
        db.add(new_dish)
    
    await db.commit()

async def update_dish_availability(db: AsyncSession, dish_id: int, restaurant_id: int, is_available: bool):
    """Обновляет доступность блюда"""
    dish = await get_dish(db, dish_id, restaurant_id)
    if dish:
        dish.is_available = is_available  # Исправлено: is_available
        await db.commit()

async def get_restaurant_dishes(db: AsyncSession, restaurant_id: int):
    """Получает все блюда ресторана"""
    result = await db.execute(
        select(Dish).filter(
            Dish.restaurant_id == restaurant_id,
            Dish.is_active == True
        )
    )
    return result.scalars().all()