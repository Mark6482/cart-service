from fastapi import FastAPI
import asyncio
import uvicorn

# Исправленные импорты - добавляем префикс src
from src.db.session import engine, Base
from src.utils.kafka.producer import event_producer
from src.utils.kafka.consumer import event_consumer
from src.api.v1.api import api_router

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
    await event_producer.start()
    asyncio.create_task(event_consumer.start())

@app.on_event("shutdown")
async def shutdown_event():
    await event_producer.stop()
    await event_consumer.stop()

@app.get("/health")
async def health_check():
    """Проверка здоровья сервиса"""
    return {"status": "healthy", "service": "cart-service"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)