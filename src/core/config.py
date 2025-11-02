import os
from typing import Optional

class Settings:
    """Настройки приложения"""
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql+asyncpg://root:root@localhost/cart_service")
    KAFKA_BOOTSTRAP_SERVERS: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    KAFKA_GROUP_ID: str = os.getenv("KAFKA_GROUP_ID", "cart-service")
    
    # Настройки приложения
    PROJECT_NAME: str = "Cart Service"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

settings = Settings()