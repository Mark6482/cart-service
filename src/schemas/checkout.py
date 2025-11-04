from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from decimal import Decimal

from src.schemas.cart_item import CartItemResponse

class DeliveryAddress(BaseModel):
    street: str = Field(..., description="Улица и дом")
    city: str = Field(..., description="Город")
    apartment: Optional[str] = Field(None, description="Квартира/офис")
    entrance: Optional[str] = Field(None, description="Подъезд")
    floor: Optional[str] = Field(None, description="Этаж")
    intercom: Optional[str] = Field(None, description="Домофон")

class CheckoutRequest(BaseModel):
    delivery_address: DeliveryAddress
    special_instructions: Optional[str] = None

class CheckoutResponse(BaseModel):
    cart_id: int
    order_id: Optional[int] = None
    restaurant_id: int
    total_price: Decimal
    fixed_price: Decimal
    items: List[CartItemResponse]
    validation_errors: List[str] = []
    is_valid: bool
    message: str = ""
    payment_status: Optional[str] = None
    transaction_id: Optional[str] = None

class DeleteResponse(BaseModel):
    message: str
    deleted_id: Optional[int] = None