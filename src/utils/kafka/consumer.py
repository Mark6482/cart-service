import asyncio
import json
import logging
from aiokafka import AIOKafkaConsumer

from src.core.config import settings
from src.services.event_handlers import (
    handle_dish_created, 
    handle_dish_updated, 
    handle_dish_availability_changed, 
    handle_dish_deleted,
    handle_user_created,  
    handle_user_updated,
    handle_user_deleted
)

logger = logging.getLogger(__name__)

class KafkaEventConsumer:
    def __init__(self, bootstrap_servers: str = settings.KAFKA_BOOTSTRAP_SERVERS):
        self.bootstrap_servers = bootstrap_servers
        self.consumer = None

    async def start(self):
        self.consumer = AIOKafkaConsumer(
            'dish.created',
            'dish.updated', 
            'dish.availability_changed',
            'dish.deleted',
            'user-events',  
            bootstrap_servers=self.bootstrap_servers,
            group_id=settings.KAFKA_GROUP_ID,
            enable_auto_commit=False,
            auto_offset_reset='earliest',
            value_deserializer=lambda v: json.loads(v.decode('utf-8')) if v else None
        )
        await self.consumer.start()
        await self.consume_events()

    async def stop(self):
        if self.consumer:
            await self.consumer.stop()

    async def consume_events(self):
        try:
            async for msg in self.consumer:
                try:
                    if not msg.value:
                        continue
                        
                    event_data = msg.value
                    event_type = event_data.get('event_type')
                    
                    # Определяем тип события и вызываем соответствующий обработчик
                    if msg.topic == 'user-events':
                        logger.info(f"Received user event: {event_type}")
                        
                        if event_type == 'user.created':
                            await handle_user_created(event_data)
                        elif event_type == 'user.updated':
                            await handle_user_updated(event_data)
                        elif event_type == 'user.deleted':
                            await handle_user_deleted(event_data)
                        else:
                            logger.warning(f"Unknown user event type: {event_type}")
                    
                    else:
                        # Обработка dish событий (существующая логика)
                        logger.info(f"Received event from restaurant-service: {event_type}")
                        
                        if event_type == 'dish.created':
                            await handle_dish_created(event_data)
                        elif event_type == 'dish.updated':
                            await handle_dish_updated(event_data)
                        elif event_type == 'dish.availability_changed':
                            await handle_dish_availability_changed(event_data)
                        elif event_type == 'dish.deleted':
                            await handle_dish_deleted(event_data)
                        else:
                            logger.warning(f"Unknown event type from restaurant-service: {event_type}")
                    
                    await self.consumer.commit()
                    
                except Exception as e:
                    logger.error(f"Error processing message: {e}")
        except Exception as e:
            logger.error(f"Consumer error: {e}")

# Глобальный экземпляр consumer
event_consumer = KafkaEventConsumer()