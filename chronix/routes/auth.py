from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.services.git.github.oauth import get_github_auth_url, exchange_code_for_token
from chronix.services.git.github.github_api import get_user
from chronix.models.db import db_manager
from chronix.utils.misc import store_token
from chronix.services.git.github.github_api import get_user_email
from chronix.utils.jwt import create_jwt_token
from fastapi.responses import JSONResponse
from chronix.config import TOKEN_KEY
from chronix.utils.auth import get_current_user

router = APIRouter()

@router.get("/login")
def login_redirect():
    return RedirectResponse(url=get_github_auth_url())


@router.post("/pat-login")
async def login_with_pat(request: Request):
  async with db_manager.get_session() as session:
    token = request.headers.get("Authorization")
    if not token:
        raise HTTPException(400, "Unauthorized")

    user = get_user(token)
    if not user.get("id"):
        raise HTTPException(401, "Invalid PAT")

    await store_token(
        session,
        user_id=user["id"],
        username=user["login"],
        email= get_user_email(token, is_bearer=False),
        token=token,
        auth_mode="PAT",
        name=user.get("name", user["login"]),
        avatar_url=user.get("avatar_url", ""),
        followers=user.get("followers", 0)
    )
    jwt_token = create_jwt_token({
        "user_id": user["id"],
        "username": user["login"],
        "auth_mode": "PAT"
    })

    response = JSONResponse({"message": "Authenticated successfully",})
    response.set_cookie(
        key=TOKEN_KEY,
        value=jwt_token,
        httponly=True,       # prevents JS access
        secure=True,         # send only over HTTPS
        samesite="Lax",      # avoid CSRF
        max_age=3600         # 1 hour
    )
    return response

@router.get("/callback")
async def oauth_callback(request: Request):
  async with db_manager.get_session() as session:
    code = request.query_params.get("code")
    if not code:
        raise HTTPException(400, "Unauthorized")

    token = exchange_code_for_token(code)
    user = get_user(token)
    if not user.get("id"):
        raise HTTPException(401, "Failed to fetch user")

    await store_token(
        session,
        user_id=user["id"],
        username=user["login"],
        email= get_user_email(token, is_bearer=True),
        name=user.get("name", user["login"]),
        avatar_url=user.get("avatar_url", ""),
        followers=user.get("followers", 0),
        token=token,
        auth_mode="OAUTH"
    )

    jwt_token = create_jwt_token({
        "user_id": user["id"],
        "username": user["login"],
        "auth_mode": "OAUTH"
    })
    response = JSONResponse({"message": "Authenticated successfully"})
    response.set_cookie(
    key=TOKEN_KEY,
    value=jwt_token,
    httponly=True,       # prevents JS access
    secure=True,         # send only over HTTPS
    samesite="Lax",      # avoid CSRF
    max_age=3600         # 1 hour
)
    return response

@router.post("/logout")
def logout():
    response = JSONResponse({"message": "Logged out Successfully"})
    response.delete_cookie(TOKEN_KEY)
    return response

@router.get("/user/profile")
async def get_user_profile(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "name": user.name,
        "avatar_url": user.avatar_url,
        "followers": user.followers,
        "auth_mode": user.auth_mode
    }
