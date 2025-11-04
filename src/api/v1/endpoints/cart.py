from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Header

from src.api.deps import get_db_session, get_user_session_dep
from src.schemas.cart import CartResponse
from src.schemas.cart_item import CartItemCreate, CartItemUpdate 
from src.schemas.checkout import DeleteResponse
from src.services.cart_service import CartService
from src.services.item_service import ItemService

router = APIRouter()

@router.get("", response_model=CartResponse)
async def get_cart(
    user_session: dict = get_user_session_dep,
    db: AsyncSession = get_db_session,
):
    """Получить корзину пользователя"""
    # ИСПРАВЛЕНО: создаем экземпляр CartService
    cart_service = CartService(db)
    cart = await cart_service.get_cart_by_user_or_session(
        user_session["user_id"], user_session["session_id"]
    )
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    return await cart_service.serialize_cart_response(cart)

@router.post("/items", response_model=CartResponse)
async def add_item_to_cart(
    item: CartItemCreate,
    x_restaurant_id: int = Header(..., alias="X-Restaurant-Id"),
    user_session: dict = get_user_session_dep,
    db: AsyncSession = get_db_session,
):
    """Добавить блюдо в корзину"""
    # Нужно получить restaurant_id из заголовков
   
    cart_service = CartService(db)
    cart = await cart_service.add_item_to_cart(
        user_session["user_id"], 
        user_session["session_id"], 
        x_restaurant_id,
        item
    )
    return await cart_service.serialize_cart_response(cart)

@router.put("/items/{item_id}", response_model=CartResponse)
async def update_cart_item(
    item_id: int,
    item_update: CartItemUpdate,
    user_session: dict = get_user_session_dep,
    db: AsyncSession = get_db_session,
):
    """Обновить элемент корзины"""
    item_service = ItemService(db)
    cart = await item_service.update_cart_item(
        user_session["user_id"], 
        user_session["session_id"], 
        item_id, 
        item_update
    )
    
    # ИСПРАВЛЕНО: создаем экземпляр CartService для сериализации
    cart_service = CartService(db)
    return await cart_service.serialize_cart_response(cart)

@router.delete("/items/{item_id}", response_model=DeleteResponse)
async def remove_item_from_cart(
    item_id: int,
    user_session: dict = get_user_session_dep,
    db: AsyncSession = get_db_session,
):
    """Удалить элемент из корзины"""
    item_service = ItemService(db)
    success = await item_service.remove_item_from_cart(
        user_session["user_id"], 
        user_session["session_id"], 
        item_id
    )
    if not success:
        raise HTTPException(status_code=404, detail="Item not found in cart")
    
    return DeleteResponse(message="Item removed from cart", deleted_id=item_id)

@router.delete("", response_model=DeleteResponse)
async def clear_cart( 
    user_session: dict = get_user_session_dep,
    db: AsyncSession = get_db_session,
):
    """Очистить корзину"""
    cart_service = CartService(db)
    cart_id = await cart_service.clear_cart(
        user_session["user_id"], 
        user_session["session_id"]
    )
    return DeleteResponse(message="Cart cleared successfully", deleted_id=cart_id)