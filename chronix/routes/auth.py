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


router = APIRouter()

@router.get("/login")
def login_redirect():
    return RedirectResponse(url=get_github_auth_url())


@router.post("/pat-login")
async def login_with_pat(request: Request, session: AsyncSession = Depends(db_manager.get_session)):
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
        method="PAT",
        name=user.get("name", user["login"]),
        avatar_url=user.get("avatar_url", ""),
        followers=user.get("followers", 0)
    )
    jwt_token = create_jwt_token({
        "user_id": user["id"],
        "username": user["login"],
        "auth_mode": "PAT"
    })

    return JSONResponse({"message": "Authenticated successfully", "token": jwt_token})


@router.get("/callback")
async def oauth_callback(request: Request, session: AsyncSession = Depends(db_manager.get_session)):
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
        method="OAUTH"
    )

    jwt_token = create_jwt_token({
        "user_id": user["id"],
        "username": user["login"],
        "auth_mode": "OAUTH"
    })
    return JSONResponse({"message": "Authenticated successfully", "token": jwt_token})
