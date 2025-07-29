from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from chronix.models.user import User
from chronix.utils.jwt import decode_jwt_token
from chronix.models.db import db_manager

security = HTTPBearer()

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> User:
    token = credentials.credentials
    payload = decode_jwt_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    session = await db_manager.get_session()
    user = await session.execute(select(User).where(User.id == payload["user_id"]))
    return user.scalar_one_or_none()
