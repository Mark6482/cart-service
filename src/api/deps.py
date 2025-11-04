from typing import Optional
from fastapi import Header, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.session import get_db

async def get_user_session(
    user_id: Optional[int] = Header(None, alias="X-User-Id"),
    session_id: Optional[str] = Header(None, alias="X-Session-Id"),
) -> dict:
    """Dependency для получения user_id и session_id из заголовков"""
    return {"user_id": user_id, "session_id": session_id}

async def get_restaurant_id(
    x_restaurant_id: Optional[int] = Header(None, alias="X-Restaurant-Id"),
) -> Optional[int]:
    """Dependency для получения restaurant_id из заголовков"""
    return x_restaurant_id

# Общие зависимости
get_db_session = Depends(get_db)
get_user_session_dep = Depends(get_user_session)
get_restaurant_id_dep = Depends(get_restaurant_id)