from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional
from decimal import Decimal

from src.schemas.cart_item import CartItemResponse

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
    restaurant_id: Optional[int]
    total_price: Decimal
    items: List[CartItemResponse] = []
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True