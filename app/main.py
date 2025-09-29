from fastapi import FastAPI, Depends, HTTPException, status, Header
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from decimal import Decimal
import uvicorn

from app.database import get_db, engine, Base
from app.schemas import (
    CartResponse, CartCreate, CartItemCreate, CartItemUpdate, 
    CheckoutRequest, CheckoutResponse, DeleteResponse, CartItemResponse
)
from app.crud import (
    get_cart_by_user_or_session, create_cart, get_cart_by_id,
    add_item_to_cart, update_cart_item, remove_item_from_cart,
    clear_cart, deactivate_cart
)

app = FastAPI(title="Cart Service", version="1.0.0")

@app.on_event("startup")
async def startup_event():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# Вспомогательные функции
async def get_or_create_cart(
    user_id: Optional[int] = None, 
    session_id: Optional[str] = None, 
    restaurant_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """Получить существующую корзину или создать новую"""
    cart = await get_cart_by_user_or_session(db, user_id, session_id)
    
    if not cart and restaurant_id:
        # Создаем новую корзину
        cart_data = CartCreate(
            user_id=user_id,
            session_id=session_id,
            restaurant_id=restaurant_id
        )
        cart = await create_cart(db, cart_data)
    
    return cart

async def get_dish_info_from_restaurant_service(dish_id: int):
    """
    Заглушка для получения информации о блюде из сервиса ресторанов
    В реальном приложении здесь был бы HTTP запрос к restaurant-service
    """
    # Заглушка - в реальности нужно делать запрос к API ресторанов
    mock_dishes = {
        1: {"name": "Пицца Маргарита", "price": Decimal('12.50'), "available": True},
        2: {"name": "Паста Карбонара", "price": Decimal('10.75'), "available": True},
        3: {"name": "Салат Цезарь", "price": Decimal('8.25'), "available": False},
        4: {"name": "Пицца Маргарита", "price": Decimal('5.5'), "available": True},
    }
    return mock_dishes.get(dish_id, {"name": "Неизвестное блюдо", "price": Decimal('0.00'), "available": False})

async def serialize_cart_response(cart) -> CartResponse:
    """Преобразует модель Cart в схему CartResponse с вычислением item_total"""
    cart_items_response = []
    for item in cart.items:
        item_total = item.dish_price * item.quantity
        cart_items_response.append(
            CartItemResponse(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=item.dish_name,
                dish_price=item.dish_price,
                quantity=item.quantity,
                special_instructions=item.special_instructions,
                item_total=item_total
            )
        )
    
    return CartResponse(
        id=cart.id,
        user_id=cart.user_id,
        session_id=cart.session_id,
        restaurant_id=cart.restaurant_id,
        total_price=cart.total_price,
        items=cart_items_response,
        created_at=cart.created_at,
        updated_at=cart.updated_at
    )

# Cart endpoints
@app.get("/cart", response_model=CartResponse)
async def get_cart(
    user_id: Optional[int] = Header(None, alias="X-User-Id"),
    session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    db: AsyncSession = Depends(get_db)
):
    cart = await get_cart_by_user_or_session(db, user_id, session_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    return await serialize_cart_response(cart)

@app.post("/cart/items", response_model=CartResponse)
async def add_item_to_cart_endpoint(
    item: CartItemCreate,
    restaurant_id: int = Header(..., alias="X-Restaurant-Id"),
    user_id: Optional[int] = Header(None, alias="X-User-Id"),
    session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    db: AsyncSession = Depends(get_db)
):
    # Получаем информацию о блюде
    dish_info = await get_dish_info_from_restaurant_service(item.dish_id)
    if not dish_info["available"]:
        raise HTTPException(status_code=400, detail="Dish is not available")
    
    # Получаем или создаем корзину
    cart = await get_or_create_cart(user_id, session_id, restaurant_id, db)
    if not cart:
        raise HTTPException(status_code=400, detail="Could not create or retrieve cart")
    
    # Добавляем элемент в корзину
    await add_item_to_cart(db, cart.id, item, dish_info["name"], dish_info["price"])
    
    # Возвращаем обновленную корзину
    updated_cart = await get_cart_by_id(db, cart.id)
    return await serialize_cart_response(updated_cart)

@app.put("/cart/items/{item_id}", response_model=CartResponse)
async def update_cart_item_endpoint(
    item_id: int,
    item_update: CartItemUpdate,
    user_id: Optional[int] = Header(None, alias="X-User-Id"),
    session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    db: AsyncSession = Depends(get_db)
):
    # Находим корзину
    cart = await get_cart_by_user_or_session(db, user_id, session_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    # Проверяем, что элемент принадлежит этой корзине
    item = await update_cart_item(db, item_id, item_update)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found in cart")
    
    # Возвращаем обновленную корзину
    updated_cart = await get_cart_by_id(db, cart.id)
    return await serialize_cart_response(updated_cart)

@app.delete("/cart/items/{item_id}", response_model=DeleteResponse)
async def remove_item_from_cart_endpoint(
    item_id: int,
    user_id: Optional[int] = Header(None, alias="X-User-Id"),
    session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    db: AsyncSession = Depends(get_db)
):
    # Находим корзину
    cart = await get_cart_by_user_or_session(db, user_id, session_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    # Удаляем элемент
    success = await remove_item_from_cart(db, item_id)
    if not success:
        raise HTTPException(status_code=404, detail="Item not found in cart")
    
    return DeleteResponse(message="Item removed from cart", deleted_id=item_id)

@app.delete("/cart", response_model=DeleteResponse)
async def clear_cart_endpoint(
    user_id: Optional[int] = Header(None, alias="X-User-Id"),
    session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    db: AsyncSession = Depends(get_db)
):
    cart = await get_cart_by_user_or_session(db, user_id, session_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    await clear_cart(db, cart.id)
    return DeleteResponse(message="Cart cleared successfully", deleted_id=cart.id)

@app.post("/cart/checkout", response_model=CheckoutResponse)
async def checkout_cart(
    checkout_request: CheckoutRequest,
    db: AsyncSession = Depends(get_db)
):
    user_id = checkout_request.user_id
    session_id = checkout_request.session_id
    
    cart = await get_cart_by_user_or_session(db, user_id, session_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    if not cart.items:
        raise HTTPException(status_code=400, detail="Cart is empty")
    
    # Валидация корзины
    validation_errors = []
    fixed_price = Decimal('0')
    
    for item in cart.items:
        # Проверяем доступность и актуальность цен блюд
        dish_info = await get_dish_info_from_restaurant_service(item.dish_id)
        
        if not dish_info["available"]:
            validation_errors.append(f"Блюдо '{item.dish_name}' недоступно для заказа")
            continue
        
        # Фиксируем текущую цену (или используем цену из корзины, если политика позволяет)
        current_price = dish_info["price"]
        fixed_price += current_price * item.quantity
        
        # Если цена изменилась, добавляем предупреждение
        if current_price != item.dish_price:
            validation_errors.append(f"Цена на '{item.dish_name}' изменилась: было {item.dish_price}, стало {current_price}")
    
    is_valid = len(validation_errors) == 0
    
    # Деактивируем корзину после checkout
    if is_valid:
        await deactivate_cart(db, cart.id)
    
    # Формируем ответ с элементами корзины
    cart_items_response = []
    for item in cart.items:
        cart_items_response.append(
            CartItemResponse(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=item.dish_name,
                dish_price=item.dish_price,
                quantity=item.quantity,
                special_instructions=item.special_instructions,
                item_total=item.dish_price * item.quantity
            )
        )
    
    return CheckoutResponse(
        cart_id=cart.id,
        restaurant_id=cart.restaurant_id,
        total_price=cart.total_price,
        fixed_price=fixed_price if fixed_price > 0 else cart.total_price,
        items=cart_items_response,
        validation_errors=validation_errors,
        is_valid=is_valid
    )

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)