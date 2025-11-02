from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional, Dict, Any
from decimal import Decimal

# 1. Самые базовые схемы - CartItem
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

# 2. Схемы корзины (используют CartItemResponse)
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

# 3. Схемы оформления заказа (используют CartItemResponse)
class CheckoutRequest(BaseModel):
    delivery_address: Dict[str, Any]
    special_instructions: Optional[str] = None

class CheckoutResponse(BaseModel):
    cart_id: int
    order_id: Optional[int] = None
    restaurant_id: int
    total_price: Decimal
    fixed_price: Decimal
    items: List[CartItemResponse]  # Использует CartItemResponse
    validation_errors: List[str] = []
    is_valid: bool
    message: str = ""
    payment_status: Optional[str] = None
    transaction_id: Optional[str] = None

# 4. Вспомогательные схемы
class DeleteResponse(BaseModel):
    message: str
    deleted_id: Optional[int] = None

# 5. Схемы событий (используют базовые типы)
class CartCheckedOutData(BaseModel):
    cart_id: int
    user_id: Optional[int]
    restaurant_id: int
    items: List[Dict[str, Any]]
    total_price: float
    delivery_address: Dict[str, Any]
    special_instructions: Optional[str] = None