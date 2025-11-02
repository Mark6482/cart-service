from fastapi import APIRouter

from src.api.v1.endpoints import cart, checkout

api_router = APIRouter()

api_router.include_router(cart.router, prefix="/cart", tags=["cart"])
api_router.include_router(checkout.router, prefix="/cart", tags=["checkout"])