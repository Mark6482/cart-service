from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import and_
from decimal import Decimal
from typing import Optional
from fastapi import HTTPException
import logging

from src.db.models.cart import Cart
from src.db.models.dish import Dish
from src.schemas.cart import CartCreate, CartResponse
from src.schemas.cart_item import CartItemResponse, CartItemCreate
from src.schemas.checkout import CheckoutRequest, CheckoutResponse
from src.utils.kafka.producer import event_producer
from src.services.dish_service import DishService

logger = logging.getLogger(__name__)

class CartService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    @staticmethod
    async def serialize_cart_response(cart) -> CartResponse:
        """Преобразует модель Cart в схему CartResponse"""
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
        
        calculated_total = await CartService.calculate_cart_total(cart)

        return CartResponse(
            id=cart.id,
            user_id=cart.user_id,
            session_id=cart.session_id,
            restaurant_id=cart.restaurant_id,
            total_price=calculated_total,
            items=cart_items_response,
            created_at=cart.created_at,
            updated_at=cart.updated_at
        )

    async def get_cart_by_user_or_session(
        self, user_id: Optional[int] = None, session_id: Optional[str] = None
    ):
        if user_id:
            result = await self.db.execute(
                select(Cart)
                .options(selectinload(Cart.items))
                .filter(and_(Cart.user_id == user_id, Cart.is_active == True))
                .order_by(Cart.created_at.desc())  
                .limit(1) 
            )
        elif session_id:
            result = await self.db.execute(
                select(Cart)
                .options(selectinload(Cart.items))
                .filter(and_(Cart.session_id == session_id, Cart.is_active == True))
                .order_by(Cart.created_at.desc()) 
                .limit(1)  
            )
        else:
            return None
        return result.scalar_one_or_none()

    async def create_cart(self, cart_data: CartCreate):
        db_cart = Cart(**cart_data.dict())
        self.db.add(db_cart)
        await self.db.commit()
        await self.db.refresh(db_cart)
        return db_cart

    async def get_or_create_cart(
        self, user_id: Optional[int] = None, session_id: Optional[str] = None, restaurant_id: Optional[int] = None
    ):
        """Получить существующую корзину или создать новую"""
        await self.deactivate_old_carts(user_id, session_id)
        
        cart = await self.get_cart_by_user_or_session(user_id, session_id)
        
        if cart:
            if cart.restaurant_id is None and restaurant_id is not None:
                cart.restaurant_id = restaurant_id
                self.db.add(cart)
                await self.db.commit()
                await self.db.refresh(cart)
        elif restaurant_id:
            cart_data = CartCreate(
                user_id=user_id,
                session_id=session_id,
                restaurant_id=restaurant_id
            )
            cart = await self.create_cart(cart_data)
        
        return cart
    
    async def deactivate_old_carts(self, user_id: Optional[int] = None, session_id: Optional[str] = None):
        """Деактивирует все старые активные корзины, оставляя только самую новую"""
        try:
            newest_cart = await self.get_cart_by_user_or_session(user_id, session_id)
            if not newest_cart:
                return
            
            if user_id:
                result = await self.db.execute(
                    select(Cart)
                    .filter(and_(
                        Cart.user_id == user_id, 
                        Cart.is_active == True,
                        Cart.id != newest_cart.id  
                    ))
                )
            elif session_id:
                result = await self.db.execute(
                    select(Cart)
                    .filter(and_(
                        Cart.session_id == session_id, 
                        Cart.is_active == True,
                        Cart.id != newest_cart.id 
                    ))
                )
            else:
                return
            
            old_carts = result.scalars().all()
            for cart in old_carts:
                cart.is_active = False
                self.db.add(cart)
            
            if old_carts:
                await self.db.commit()
                logger.info(f"Deactivated {len(old_carts)} old carts for user_id={user_id}, session_id={session_id}")
                
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error deactivating old carts: {e}")

    async def add_item_to_cart(
        self, user_id: Optional[int], session_id: Optional[str], restaurant_id: int, item: CartItemCreate
    ):
        from .item_service import ItemService

        if user_id:
            user_has_cart = await self.check_user_has_active_cart(user_id)
            if not user_has_cart:
                raise HTTPException(
                    status_code=404,
                    detail=f"User with id {user_id} not found or doesn't have an active cart"
                )
        
        dish_service = DishService(self.db)
        dish_info = await dish_service.get_dish_info(item.dish_id, restaurant_id)
        
        cart = await self.get_or_create_cart(user_id, session_id, restaurant_id)
        if not cart:
            raise HTTPException(status_code=400, detail="Could not create or retrieve cart")
        
        if cart.restaurant_id is None:
            cart.restaurant_id = restaurant_id
            self.db.add(cart)
            await self.db.commit()
            await self.db.refresh(cart)

        item_service = ItemService(self.db)
        await item_service.add_item_to_cart(cart.id, item, dish_info["name"], dish_info["price"])
        
        return await self.get_cart_by_id(cart.id)
    
    async def check_user_has_active_cart(self, user_id: int) -> bool:
        """Проверяет существование пользователя через наличие активной корзины"""
        try:
            result = await self.db.execute(
                select(Cart)
                .filter(Cart.user_id == user_id)
                .limit(1)
            )
            existing_cart = result.scalar_one_or_none()
            
            return existing_cart is not None
            
        except Exception as e:
            logger.error(f"Error checking user existence via cart: {e}")
            return False

    async def get_cart_by_id(self, cart_id: int):
        result = await self.db.execute(
            select(Cart)
            .options(selectinload(Cart.items))
            .filter(Cart.id == cart_id)
        )
        return result.scalar_one_or_none()

    async def update_cart_total(self, cart_id: int):
        cart = await self.get_cart_by_id(cart_id)
        if cart:
            total = Decimal('0')
            for item in cart.items:
                total += item.dish_price * item.quantity
            cart.total_price = total
            await self.db.commit()
            await self.db.refresh(cart)
        return cart

    async def clear_cart(self, user_id: Optional[int], session_id: Optional[str]):
        cart = await self.get_cart_by_user_or_session(user_id, session_id)
        if not cart:
            raise HTTPException(status_code=404, detail="Cart not found")
        
        for item in cart.items:
            await self.db.delete(item)
        cart.total_price = Decimal('0')
        await self.db.commit()
        return cart.id

    async def deactivate_cart(self, cart_id: int):
        cart = await self.get_cart_by_id(cart_id)
        if cart:
            cart.is_active = False
            await self.db.commit()
        return cart

    async def checkout_cart(
        self, user_id: Optional[int], session_id: Optional[str], checkout_request: CheckoutRequest
    ):
        await self.deactivate_old_carts(user_id, session_id)
        
        cart = await self.get_cart_by_user_or_session(user_id, session_id)
        if not cart:
            raise HTTPException(
                status_code=404, 
                detail=f"Cart not found for user_id: {user_id}, session_id: {session_id}"
            )
        
        if not cart.items:
            raise HTTPException(status_code=400, detail="Cart is empty")
        
        await self.update_cart_total(cart.id)

        dish_service = DishService(self.db)
        validation_errors, fixed_price = await dish_service.validate_cart_items(cart)
        
        is_valid = len(validation_errors) == 0
        payment_status = None
        transaction_id = None

        if is_valid:
            if fixed_price > 0:
                payment_status = "paid"
                import uuid as _uuid
                transaction_id = str(_uuid.uuid4())
            else:
                payment_status = "failed"

            delivery_address_dict = {}
            if checkout_request.delivery_address:
                delivery_address_dict = checkout_request.delivery_address.dict()
            
            cart_data = {
                "cart_id": cart.id,
                "user_id": user_id,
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
                "delivery_address": delivery_address_dict,
                "special_instructions": checkout_request.special_instructions,
                "payment": {
                    "status": payment_status,
                    "transaction_id": transaction_id
                }
            }
            
            await event_producer.send_cart_checked_out(cart_data)
            
            await self.deactivate_cart(cart.id)
            
            new_cart = await self.create_new_cart_after_checkout(user_id, session_id)
            logger.info(f"Created new empty cart after checkout: {new_cart.id}")
        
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
        
        actual_total = fixed_price if fixed_price > 0 else cart.total_price

        return CheckoutResponse(
            cart_id=cart.id,  
            restaurant_id=cart.restaurant_id,
            total_price=cart.total_price,
            fixed_price=actual_total,
            items=cart_items_response,
            validation_errors=validation_errors,
            is_valid=is_valid,
            message="Cart checked out successfully" if is_valid else "Validation failed",
            payment_status=payment_status,
            transaction_id=transaction_id
        )
    
    async def create_new_cart_after_checkout(
        self, 
        user_id: Optional[int], 
        session_id: Optional[str]
    ) -> Cart:
        """Создает новую пустую корзину после оформления заказа"""
        try:
            new_cart = Cart(
                user_id=user_id,
                session_id=session_id,
                total_price=0,
                is_active=True
            )
            
            self.db.add(new_cart)
            await self.db.commit()
            await self.db.refresh(new_cart)
            
            logger.info(f"Created new cart after checkout: id={new_cart.id}, user_id={user_id}")
            return new_cart
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error creating new cart after checkout: {e}")
            raise HTTPException(
                status_code=500, 
                detail="Failed to create new cart after checkout"
            )

    @staticmethod
    async def calculate_cart_total(cart: Cart) -> Decimal:
        """Статический метод для расчета суммы корзины без сохранения в БД"""
        total = Decimal('0')
        for item in cart.items:
            total += Decimal(str(item.dish_price)) * item.quantity
        return total
    
    async def create_user_cart(self, user_id: int):
        """Создание корзины для нового пользователя"""
        try:
            existing_cart = await self.get_cart_by_user_or_session(user_id=user_id)
            if existing_cart:
                logger.info(f"Cart already exists for user: {user_id}")
                return existing_cart
            
            cart_data = {
                "user_id": user_id,
                "session_id": None,
                "restaurant_id": None, 
                "is_active": True
            }
            
            new_cart = Cart(**cart_data)
            self.db.add(new_cart)
            await self.db.commit()
            await self.db.refresh(new_cart)
            
            logger.info(f"Created cart for user: {user_id}")
            return new_cart
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error creating cart for user {user_id}: {e}")
            raise

    async def get_cart_by_user_id(self, user_id: int):
        """Получение корзины по ID пользователя"""
        result = await self.db.execute(
            select(Cart)
            .options(selectinload(Cart.items))
            .filter(and_(Cart.user_id == user_id, Cart.is_active == True))
        )
        return result.scalar_one_or_none()

    async def deactivate_user_cart(self, user_id: int):
        """Деактивация корзины пользователя"""
        cart = await self.get_cart_by_user_id(user_id)
        if cart:
            return await self.deactivate_cart(cart.id)
        return None