from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, ForeignKey, Text, Numeric
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)  # ID пользователя из user-service
    session_id = Column(String, index=True)  # Для неавторизованных пользователей
    restaurant_id = Column(Integer)  # Ресторан, к которому привязана корзина
    total_price = Column(Numeric(10, 2), default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    items = relationship("CartItem", back_populates="cart", cascade="all, delete-orphan")


class Dish(Base):
    __tablename__ = "dishes"
    
    id = Column(Integer, primary_key=True, index=True)
    restaurant_id = Column(Integer, index=True)
    category_id = Column(Integer, index=True)
    name = Column(String, index=True)
    description = Column(Text, nullable=True)
    price = Column(Numeric(10, 2))
    # Map ORM attribute is_available to DB column 'available' to match existing schema
    is_available = Column('available', Boolean, default=True)
    is_active = Column(Boolean, default=True)
    image_url = Column(String, nullable=True)
    preparation_time = Column(Integer, nullable=True)  # в минутах
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, index=True)
    cart_id = Column(Integer, ForeignKey("carts.id"))
    dish_id = Column(Integer)  # ID блюда из restaurant-service
    dish_name = Column(String)
    dish_price = Column(Numeric(10, 2))  # Цена на момент добавления
    quantity = Column(Integer, default=1)
    special_instructions = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    cart = relationship("Cart", back_populates="items")