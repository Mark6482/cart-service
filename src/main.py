from fastapi import FastAPI
import asyncio
import uvicorn
import logging

# Исправленные импорты - добавляем префикс src
from src.db.session import engine, Base
from src.utils.kafka.producer import event_producer
from src.utils.kafka.consumer import event_consumer
from src.api.v1.api import api_router

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Cart Service", 
    description="Микросервис корзины",
    version="1.0.0"
    )

# Подключаем роутеры
app.include_router(api_router, prefix="/api/v1")

@app.on_event("startup")
async def startup_event():
    # Создаем таблицы
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Запускаем Kafka producer и consumer
    try:
        await event_producer.start()
        logger.info("Kafka producer initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Kafka producer: {e}")

    try:
        asyncio.create_task(event_consumer.start())
        logger.info("Kafka consumer started successfully")
    except Exception as e:
        logger.error(f"Failed to start Kafka consumer: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    try:
        await event_producer.stop()
        logger.info("Kafka producer stopped")
    except Exception as e:
        logger.error(f"Error stopping Kafka producer: {e}")
    
    try:
        await event_consumer.stop()
        logger.info("Kafka consumer stopped")
    except Exception as e:
        logger.error(f"Error stopping Kafka consumer: {e}")

@app.get("/health")
async def health_check():
    """Проверка здоровья сервиса"""
    kafka_status = "connected" if event_producer.producer else "disconnected"
    return {"status": "healthy", 
            "service": "cart-service",
            "kafka": kafka_status
            }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)