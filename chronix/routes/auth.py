from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.services.git.github.oauth import get_github_auth_url, exchange_code_for_token
from chronix.services.git.github.github_api import get_user
from chronix.models.db import db_manager
from chronix.utils.misc import store_token

router = APIRouter()

@router.get("/login")
def login_redirect():
    return RedirectResponse(url=get_github_auth_url())


@router.post("/pat-login")
async def login_with_pat(request: Request, session: AsyncSession = Depends(db_manager.get_session)):
    token = request.headers.get("Authorization")
    if not token:
        raise HTTPException(400, "Missing Authorization header")

    user = get_user(token)
    if not user.get("id"):
        raise HTTPException(401, "Invalid PAT")

    await store_token(
        session,
        user_id=user["id"],
        username=user["login"],
        email=user.get("email", ""),
        token=token,
        method="PAT"
    )

    return {"message": "Authenticated via PAT", "user": user}


@router.get("/callback")
async def oauth_callback(request: Request, session: AsyncSession = Depends(db_manager.get_session)):
    code = request.query_params.get("code")
    if not code:
        raise HTTPException(400, "Missing code")

    token = exchange_code_for_token(code)
    user = get_user(token)
    if not user.get("id"):
        raise HTTPException(401, "Failed to fetch user")

    await store_token(
        session,
        user_id=user["id"],
        username=user["login"],
        email=user.get("email", ""),
        token=token,
        method="OAUTH"
    )

    return RedirectResponse("/dashboard")
