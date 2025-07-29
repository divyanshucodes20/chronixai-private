from fastapi import HTTPException, status, Request
from sqlalchemy import select
from chronix.models.user import User
from chronix.utils.jwt import decode_jwt_token
from chronix.models.db import db_manager
from chronix.config import TOKEN_KEY


async def get_current_user(request:Request) -> User:
    token = request.cookies.get(TOKEN_KEY)
    payload = decode_jwt_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    async with db_manager.get_session() as session:
     result = await session.execute(select(User).where(User.id == str(payload["user_id"])))
     return result.scalar_one_or_none()

