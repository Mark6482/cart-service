from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_db_session, get_user_session_dep
from src.schemas.checkout import CheckoutRequest, CheckoutResponse
from src.services.cart_service import CartService

router = APIRouter()

@router.post("/checkout", response_model=CheckoutResponse)
async def checkout_cart(
    checkout_request: CheckoutRequest,
    user_session: dict = get_user_session_dep,
    db: AsyncSession = get_db_session,
):
    """Оформить заказ из корзины"""
    cart_service = CartService(db)
    result = await cart_service.checkout_cart(
        user_session["user_id"],
        user_session["session_id"],
        checkout_request
    )
    
    if not result:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    return result