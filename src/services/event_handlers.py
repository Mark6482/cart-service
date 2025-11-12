import logging

from src.db.session import AsyncSessionLocal
from src.services.cart_service import CartService
from src.services.dish_service import DishService

logger = logging.getLogger(__name__)

async def handle_dish_created(event_data: dict):
    """Обработка события создания блюда"""
    logger.info(f"Handling dish_created event: {event_data}")
    
    try:
        data = event_data['data']
        
        async with AsyncSessionLocal() as db:
            dish_service = DishService(db)
            dish_data = {
                "id": data['dish_id'],
                "restaurant_id": data['restaurant_id'],
                "category_id": data.get('category_id'),
                "name": data['name'],
                "description": data.get('description'),
                "price": data['price'],
                "is_available": data.get('is_available', True),
                "image_url": data.get('image_url'),
                "preparation_time": data.get('preparation_time')
            }
            
            await dish_service.create_or_update_dish(dish_data)
            logger.info(f"Successfully created/updated dish {data['dish_id']}")
            
    except Exception as e:
        logger.error(f"Error handling dish_created event: {e}", exc_info=True)

async def handle_dish_updated(event_data: dict):
    """Обработка события обновления блюда"""
    logger.info(f"Handling dish_updated event: {event_data}")
    
    try:
        data = event_data['data']
        
        async with AsyncSessionLocal() as db:
            dish_service = DishService(db)
            dish_data = {
                "id": data['dish_id'],
                "restaurant_id": data['restaurant_id'],
                "category_id": data.get('category_id'),
                "name": data.get('name'),
                "description": data.get('description'),
                "price": data.get('price'),
                "is_available": data.get('is_available'),
                "image_url": data.get('image_url'),
                "preparation_time": data.get('preparation_time')
            }
            
            # Убираем None значения
            dish_data = {k: v for k, v in dish_data.items() if v is not None}
            
            await dish_service.create_or_update_dish(dish_data)
            logger.info(f"Successfully updated dish {data['dish_id']}")
            
    except Exception as e:
        logger.error(f"Error handling dish_updated event: {e}", exc_info=True)

async def handle_dish_availability_changed(event_data: dict):
    """Обработка события изменения доступности блюда"""
    logger.info(f"Handling dish_availability_changed event: {event_data}")
    
    try:
        data = event_data['data']
        
        async with AsyncSessionLocal() as db:
            dish_service = DishService(db)
            await dish_service.update_dish_availability(
                data['dish_id'], data['restaurant_id'], data['is_available']
            )
            logger.info(f"Updated dish {data['dish_id']} availability to {data['is_available']}")
            
    except Exception as e:
        logger.error(f"Error handling dish_availability_changed event: {e}", exc_info=True)

async def handle_dish_deleted(event_data: dict):
    """Обработка события удаления блюда"""
    logger.info(f"Handling dish_deleted event: {event_data}")
    
    try:
        data = event_data['data']
        
        async with AsyncSessionLocal() as db:
            dish_service = DishService(db)
            dish = await dish_service.get_dish(data['dish_id'], data['restaurant_id'])
            if dish:
                dish.is_active = False
                await db.commit()
                logger.info(f"Marked dish {data['dish_id']} as inactive")
            
    except Exception as e:
        logger.error(f"Error handling dish_deleted event: {e}", exc_info=True)

async def handle_user_created(event_data: dict):
    """Обработка создания нового пользователя"""
    db = None
    try:
        user_data = event_data.get('data', {})
        user_id = user_data.get('id')
        
        if not user_id:
            logger.error("User created event missing user ID")
            return
        
        logger.info(f"Creating cart for new user: {user_id}")
        
        db = AsyncSessionLocal()
        cart_service = CartService(db)
        
        # Проверяем, нет ли уже корзины для этого пользователя
        existing_cart = await cart_service.get_cart_by_user_or_session(user_id=user_id)
        if existing_cart:
            logger.info(f"Cart already exists for user: {user_id}")
            return
        
        # Создаем новую корзину для пользователя
        await cart_service.create_user_cart(user_id)
        await db.commit()  # Явно коммитим изменения
        logger.info(f"Successfully created cart for user: {user_id}")
        
    except Exception as e:
        if db:
            await db.rollback()  # Откатываем в случае ошибки
        logger.error(f"Error handling user.created event: {e}")
    finally:
        if db:
            await db.close()  # Всегда закрываем сессию

async def handle_user_updated(event_data: dict):
    """Обработка обновления пользователя"""
    try:
        user_data = event_data.get('data', {})
        user_id = user_data.get('id')
        
        logger.info(f"User updated event received for user: {user_id}")
        # Пока просто логируем
        
    except Exception as e:
        logger.error(f"Error handling user.updated event: {e}")

async def handle_user_deleted(event_data: dict):
    """Обработка удаления пользователя"""
    db = None
    try:
        user_data = event_data.get('data', {})
        user_id = user_data.get('id')
        
        if not user_id:
            logger.error("User deleted event missing user ID")
            return
        
        logger.info(f"Deleting cart for user: {user_id}")
        
        db = AsyncSessionLocal()
        cart_service = CartService(db)
        
        cart = await cart_service.get_cart_by_user_or_session(user_id=user_id)
        if cart:
            await cart_service.deactivate_cart(cart.id)
            await db.commit() 
            logger.info(f"Successfully deactivated cart for deleted user: {user_id}")
        else:
            logger.info(f"No active cart found for deleted user: {user_id}")
            
    except Exception as e:
        if db:
            await db.rollback()  
        logger.error(f"Error handling user.deleted event: {e}")
    finally:
        if db:
            await db.close()