from pydantic import BaseModel
from decimal import Decimal
from typing import Optional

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