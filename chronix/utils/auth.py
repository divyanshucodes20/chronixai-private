from fastapi import HTTPException, Request, status
from sqlalchemy import select

from chronix.config import CRON_JOB_TRIGGER_PASSWORD
from chronix.models.db import db_manager
from chronix.models.org import OrgUser
from chronix.models.user import User
from chronix.utils.jwt import decode_jwt_token


async def get_current_user(request: Request) -> User:
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Unauthorized")
    token = auth_header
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


async def get_current_org_user(request: Request, org_id: str) -> OrgUser:
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Unauthorized")
    token = auth_header
    payload = decode_jwt_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Unauthorized")
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Unauthorized")
    async with db_manager.get_session() as session:
        # ensure that the base user exists
        user_q = await session.execute(select(User).where(User.id == user_id))
        user = user_q.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Unauthorized")
        # now verify org membership
        org_user_q = await session.execute(
            select(OrgUser).where(OrgUser.user_id == user_id,
                                  OrgUser.org_id == org_id))
        org_user = org_user_q.scalar_one_or_none()
        if not org_user:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="User not part of this organization")
        return org_user
