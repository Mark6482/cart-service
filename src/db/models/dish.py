from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Numeric
from sqlalchemy.sql import func

from src.db.session import Base

class Dish(Base):
    __tablename__ = "dishes"
    
    id = Column(Integer, primary_key=True, index=True)
    restaurant_id = Column(Integer, index=True)
    category_id = Column(Integer, index=True)
    name = Column(String, index=True)
    description = Column(Text, nullable=True)
    price = Column(Numeric(10, 2))
    is_available = Column('available', Boolean, default=True)
    is_active = Column(Boolean, default=True)
    image_url = Column(String, nullable=True)
    preparation_time = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())