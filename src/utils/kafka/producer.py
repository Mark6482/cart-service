import json
import uuid
from datetime import datetime
from aiokafka import AIOKafkaProducer
import logging

from src.core.config import settings

logger = logging.getLogger(__name__)

class KafkaEventProducer:
    def __init__(self, bootstrap_servers: str = settings.KAFKA_BOOTSTRAP_SERVERS):
        self.bootstrap_servers = bootstrap_servers
        self.producer = None

    async def start(self):
        self.producer = AIOKafkaProducer(
            bootstrap_servers=self.bootstrap_servers
        )
        await self.producer.start()

    async def stop(self):
        if self.producer:
            await self.producer.stop()

    async def send_cart_checked_out(self, cart_data: dict):
        """Отправка события оформления корзины"""
        event = {
            "event_id": str(uuid.uuid4()),
            "event_type": "cart.checked_out",
            "timestamp": datetime.utcnow().isoformat(),
            "source_service": "cart-service",
            "data": cart_data
        }
        
        try:
            await self.producer.send_and_wait(
                "cart.checked_out",
                json.dumps(event).encode('utf-8')
            )
            logger.info(f"Cart checked out event sent: {cart_data['cart_id']}")
        except Exception as e:
            logger.error(f"Failed to send cart checked out event: {e}")

# Глобальный экземпляр producer
event_producer = KafkaEventProducer()