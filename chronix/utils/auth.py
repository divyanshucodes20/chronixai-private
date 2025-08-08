from fastapi import HTTPException, Request, status
from sqlalchemy import select

from chronix.config import CRON_JOB_TRIGGER_PASSWORD, TOKEN_KEY
from chronix.models.db import db_manager
from chronix.models.user import User
from chronix.utils.jwt import decode_jwt_token


async def get_current_user(request: Request) -> User:
    token = request.cookies.get(TOKEN_KEY)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Unauthorized")

    payload = decode_jwt_token(token)
    if not payload or not payload.get("user_id"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Unauthorized")

    async with db_manager.get_session() as session:
        result = await session.execute(
            select(User).where(User.id == payload["user_id"]))
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Unauthorized")

        return user


def verify_pass_of_cron(password: str) -> bool:
    return password == CRON_JOB_TRIGGER_PASSWORD
