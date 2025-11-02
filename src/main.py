from fastapi import FastAPI, Depends, HTTPException, status, Header
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from decimal import Decimal
import asyncio
import uvicorn

from app.database import get_db, engine, Base
from app.schemas import (
    CartResponse, CartCreate, CartItemCreate, CartItemUpdate,
    CheckoutRequest, CheckoutResponse, DeleteResponse
)
from app.schemas import CartItemResponse
from app.crud_cart import (
    get_cart_by_user_or_session, create_cart, get_cart_by_id,
    clear_cart, deactivate_cart
)
from app.crud_item import (
    add_item_to_cart, update_cart_item, remove_item_from_cart
)
from app.kafka.producer import event_producer
from app.kafka.consumer import event_consumer
from app.models import Dish  # Добавляем модель Dish

app = FastAPI(title="Cart Service", version="1.0.0")

@app.on_event("startup")
async def startup_event():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Запускаем Kafka producer и consumer
    await event_producer.start()
    asyncio.create_task(event_consumer.start())

@app.on_event("shutdown")
async def shutdown_event():
    await event_producer.stop()
    await event_consumer.stop()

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

async def get_dish_info(db: AsyncSession, dish_id: int, restaurant_id: int):
    """
    Получаем информацию о блюде из локальной базы (обновляется через Kafka события)
    """
    from sqlalchemy.future import select
    
    result = await db.execute(
        select(Dish).filter(
            Dish.id == dish_id, 
            Dish.restaurant_id == restaurant_id,
            Dish.is_active == True
        )
    )
    dish = result.scalar_one_or_none()
    
    if not dish:
        raise HTTPException(
            status_code=404, 
            detail=f"Dish {dish_id} not found in restaurant {restaurant_id}"
        )
    
    if not dish.is_available:
        raise HTTPException(
            status_code=400, 
            detail=f"Dish {dish.name} is not available"
        )
    
    return {
        "name": dish.name,
        "price": dish.price,
        "available": dish.is_available,
        "category_id": dish.category_id
    }

async def validate_cart_items(db: AsyncSession, cart):
    """
    Валидация всех блюд в корзине - проверяем актуальность цен и доступность
    """
    validation_errors = []
    fixed_price = Decimal('0')
    
    for item in cart.items:
        try:
            dish_info = await get_dish_info(db, item.dish_id, cart.restaurant_id)
            
            # Проверяем, не изменилась ли цена
            current_price = dish_info["price"]
            if current_price != item.dish_price:
                validation_errors.append(
                    f"Цена на '{item.dish_name}' изменилась: было {item.dish_price}, стало {current_price}"
                )
            
            fixed_price += current_price * item.quantity
            
        except HTTPException as e:
            validation_errors.append(f"Ошибка валидации блюда '{item.dish_name}': {e.detail}")
    
    return validation_errors, fixed_price

async def serialize_cart_response(cart) -> CartResponse:
    """Преобразует модель Cart в схему CartResponse с вычислением item_total"""
    from app.schemas import CartItemResponse
    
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
    # Получаем информацию о блюде из базы (обновляется через Kafka события)
    dish_info = await get_dish_info(db, item.dish_id, restaurant_id)
    
    # Получаем или создаем корзину
    cart = await get_or_create_cart(user_id, session_id, restaurant_id, db)
    if not cart:
        raise HTTPException(status_code=400, detail="Could not create or retrieve cart")
    
    # Добавляем элемент в корзину
    await add_item_to_cart(
        db, cart.id, item, dish_info["name"], dish_info["price"]
    )
    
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
    
    # Обновляем элемент корзины
    updated_item = await update_cart_item(db, item_id, item_update)
    if not updated_item:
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
async def checkout_cart_endpoint(
    checkout_request: CheckoutRequest,
    user_id: Optional[int] = Header(None, alias="X-User-Id"),
    session_id: Optional[str] = Header(None, alias="X-Session-Id"),
    db: AsyncSession = Depends(get_db)
):
    # Используем user_id и session_id только из заголовков
    actual_user_id = user_id
    actual_session_id = session_id
    
    cart = await get_cart_by_user_or_session(db, actual_user_id, actual_session_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    if not cart.items:
        raise HTTPException(status_code=400, detail="Cart is empty")
    
    # Валидация всех блюд в корзине
    validation_errors, fixed_price = await validate_cart_items(db, cart)
    
    is_valid = len(validation_errors) == 0
    
    payment_status = None
    transaction_id = None

    if is_valid:
        # Простая имитация оплаты: принимаем оплату, если сумма > 0
        # Здесь может быть интеграция с внешней платёжной системой
        if fixed_price > 0:
            payment_status = "paid"
            import uuid as _uuid
            transaction_id = str(_uuid.uuid4())
        else:
            payment_status = "failed"

        # Отправляем событие оформления корзины
        cart_data = {
            "cart_id": cart.id,
            "user_id": actual_user_id,
            "restaurant_id": cart.restaurant_id,
            "items": [
                {
                    "dish_id": item.dish_id,
                    "dish_name": item.dish_name,
                    "quantity": item.quantity,
                    "price": float(item.dish_price),
                    "special_instructions": item.special_instructions
                }
                for item in cart.items
            ],
            "total_price": float(cart.total_price),
            "delivery_address": checkout_request.delivery_address,
            "special_instructions": checkout_request.special_instructions,
            "payment": {
                "status": payment_status,
                "transaction_id": transaction_id
            }
        }
        
        await event_producer.send_cart_checked_out(cart_data)
        
        # Деактивируем корзину после успешного оформления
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
        is_valid=is_valid,
        message="Cart checked out successfully" if is_valid else "Validation failed",
        payment_status=payment_status,
        transaction_id=transaction_id
    )

@app.get("/health")
async def health_check():
    """Проверка здоровья сервиса"""
    return {"status": "healthy", "service": "cart-service"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)