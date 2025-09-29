from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional, Dict
from decimal import Decimal

# Cart Item Schemas
class CartItemBase(BaseModel):
    dish_id: int
    quantity: int = 1
    special_instructions: Optional[str] = None

class CartItemCreate(CartItemBase):
    pass

class CartItemUpdate(BaseModel):
    quantity: Optional[int] = None
    special_instructions: Optional[str] = None

class CartItemResponse(BaseModel):
    id: int
    dish_id: int
    dish_name: str
    dish_price: Decimal
    quantity: int
    special_instructions: Optional[str]
    item_total: Decimal

    class Config:
        from_attributes = True

# Cart Schemas
class CartBase(BaseModel):
    user_id: Optional[int] = None
    session_id: Optional[str] = None
    restaurant_id: int

class CartCreate(CartBase):
    pass

class CartResponse(BaseModel):
    id: int
    user_id: Optional[int]
    session_id: Optional[str]
    restaurant_id: int
    total_price: Decimal
    items: List[CartItemResponse] = []
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True

# Checkout Schemas
class CheckoutRequest(BaseModel):
    user_id: Optional[int] = None
    session_id: Optional[str] = None

class CheckoutResponse(BaseModel):
    cart_id: int
    restaurant_id: int
    total_price: Decimal
    fixed_price: Decimal  # Зафиксированная цена после валидации
    items: List[CartItemResponse]
    validation_errors: List[str] = []
    is_valid: bool

class DeleteResponse(BaseModel):
    message: str
    deleted_id: Optional[int] = None