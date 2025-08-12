from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from chronix.config import CLIENT_URL, TOKEN_KEY
from chronix.models.db import db_manager
from chronix.services.git.github.github_api import get_user, get_user_email
from chronix.services.git.github.oauth import (exchange_code_for_token,
                                               get_github_auth_url)
from chronix.utils.auth import get_current_user
from chronix.utils.jwt import create_jwt_token
from chronix.utils.misc import store_token

router = APIRouter()


@router.get("/")
def read_root():
    return {"message": "Welcome to the Chronix AI"}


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

        no_of_repos = user.get("public_repos", 0) + user.get(
            "total_private_repos", 0)

        user_id = await store_token(session,
                                    github_id=user["id"],
                                    username=user["login"],
                                    email=get_user_email(token,
                                                         is_bearer=False),
                                    token=token,
                                    auth_mode="PAT",
                                    name=user.get("name", user["login"]),
                                    avatar_url=user.get("avatar_url", ""),
                                    followers=user.get("followers", 0),
                                    no_of_repos=no_of_repos)

        jwt_token = create_jwt_token({
            "user_id": user_id,
            "github_id": user["id"],
            "username": user["login"],
            "auth_mode": "PAT"
        })

        response = JSONResponse({"message": "Authenticated successfully"})
        response.set_cookie(key=TOKEN_KEY,
                            value=jwt_token,
                            httponly=True,
                            secure=True,
                            samesite="Lax",
                            domain="chronixai.dev",
                            max_age=2592000)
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

        no_of_repos = user.get("public_repos", 0) + user.get(
            "total_private_repos", 0)

        user_id = await store_token(session,
                                    github_id=user["id"],
                                    username=user["login"],
                                    email=get_user_email(token,
                                                         is_bearer=True),
                                    name=user.get("name", user["login"]),
                                    avatar_url=user.get("avatar_url", ""),
                                    followers=user.get("followers", 0),
                                    token=token,
                                    no_of_repos=no_of_repos,
                                    auth_mode="OAUTH")

        jwt_token = create_jwt_token({
            "user_id": user_id,
            "github_id": user["id"],
            "username": user["login"],
            "auth_mode": "OAUTH"
        })

        response = RedirectResponse(url=CLIENT_URL + "/dashboard")
        response.set_cookie(key=TOKEN_KEY,
                            value=jwt_token,
                            httponly=True,
                            secure=True,
                            samesite="Lax",
                            domain="chronixai.dev",
                            max_age=2592000)
        return response


@router.post("/logout")
def logout():
    response = JSONResponse({"message": "Logged out Successfully"})
    response.delete_cookie(key=TOKEN_KEY,
                           httponly=True,
                           secure=True,
                           samesite="Lax",
                           domain="chronixai.dev")
    return response


@router.get("/user/profile")
async def get_user_profile(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")

    return {
        "user_id": user.id,
        "github_id": user.github_id,
        "username": user.username,
        "email": user.email,
        "name": user.name,
        "avatar_url": user.avatar_url,
        "followers": user.followers,
        "auth_mode": user.auth_mode,
        "no_of_repos": user.no_of_repos,
        "created_at": user.created_at
    }
