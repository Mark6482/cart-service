import logging
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import AsyncSessionLocal
from app.crud_dish import create_or_update_dish, update_dish_availability

logger = logging.getLogger(__name__)

async def handle_dish_created(event_data: dict):
    """Обработка события создания блюда"""
    logger.info(f"Handling dish_created event: {event_data}")
    
    try:
        data = event_data['data']
        
        async with AsyncSessionLocal() as db:
            dish_data = {
                "id": data['dish_id'],
                "restaurant_id": data['restaurant_id'],
                "category_id": data.get('category_id'),
                "name": data['name'],
                "description": data.get('description'),
                "price": data['price'],
                "available": data.get('available', True),
                "image_url": data.get('image_url'),
                "preparation_time": data.get('preparation_time')
            }
            
            await create_or_update_dish(db, dish_data)
            logger.info(f"Successfully created/updated dish {data['dish_id']}")
            
    except Exception as e:
        logger.error(f"Error handling dish_created event: {e}", exc_info=True)

async def handle_dish_updated(event_data: dict):
    """Обработка события обновления блюда"""
    logger.info(f"Handling dish_updated event: {event_data}")
    
    try:
        data = event_data['data']
        
        async with AsyncSessionLocal() as db:
            dish_data = {
                "id": data['dish_id'],
                "restaurant_id": data['restaurant_id'],
                "category_id": data.get('category_id'),
                "name": data.get('name'),
                "description": data.get('description'),
                "price": data.get('price'),
                "available": data.get('available'),
                "image_url": data.get('image_url'),
                "preparation_time": data.get('preparation_time')
            }
            
            # Убираем None значения
            dish_data = {k: v for k, v in dish_data.items() if v is not None}
            
            await create_or_update_dish(db, dish_data)
            logger.info(f"Successfully updated dish {data['dish_id']}")
            
    except Exception as e:
        logger.error(f"Error handling dish_updated event: {e}", exc_info=True)

async def handle_dish_availability_changed(event_data: dict):
    """Обработка события изменения доступности блюда"""
    logger.info(f"Handling dish_availability_changed event: {event_data}")
    
    try:
        data = event_data['data']
        
        async with AsyncSessionLocal() as db:
            await update_dish_availability(
                db, data['dish_id'], data['restaurant_id'], data['available']
            )
            logger.info(f"Updated dish {data['dish_id']} availability to {data['available']}")
            
    except Exception as e:
        logger.error(f"Error handling dish_availability_changed event: {e}", exc_info=True)