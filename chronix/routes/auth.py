import requests
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select

from chronix.config import CLIENT_URL, TOKEN_KEY
from chronix.models.db import db_manager
from chronix.models.org import OrgUser
from chronix.services.git.github.github_api import get_user, get_user_email
from chronix.services.git.github.oauth import (exchange_code_for_token,
                                               get_github_auth_url)
from chronix.services.notification import create_notification_service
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
async def login_with_pat(request: Request, background_tasks: BackgroundTasks):
    notification_srv = create_notification_service()
    async with db_manager.get_session() as session:
        token = request.headers.get("Authorization")
        if not token:
            raise HTTPException(400, "Unauthorized")

        user = get_user(token)
        if not user.get("id"):
            raise HTTPException(401, "Invalid PAT")

        try:
            email = get_user_email(token, is_bearer=False)
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 403:
                await notification_srv.emit_error(
                    f"Failed to fetch user email for  user_id={user['id']}  lack scope"
                )
                raise HTTPException(
                    403,
                    "Token lacks required scopes to fetch user email. "
                    "Please provide a PAT with 'user:email' scope.",
                )
            else:
                await notification_srv.emit_error(
                    f"Failed to fetch user email for user_id={user['id']}")
                raise HTTPException(500, "Failed to fetch user email")

        no_of_repos = user.get("public_repos", 0) + user.get(
            "total_private_repos", 0)

        user_id = await store_token(session,
                                    github_id=user["id"],
                                    username=user["login"],
                                    email=email,
                                    token=token,
                                    auth_mode="PAT",
                                    name=user.get("name", user["login"]),
                                    avatar_url=user.get("avatar_url", ""),
                                    followers=user.get("followers", 0),
                                    no_of_repos=no_of_repos,
                                    background_tasks=background_tasks)

        jwt_token = create_jwt_token({
            "user_id": user_id,
            "github_id": user["id"],
            "username": user["login"],
            "auth_mode": "PAT",
        })

        response = JSONResponse({"message": "Authenticated successfully"})
        response.set_cookie(
            key=TOKEN_KEY,
            value=jwt_token,
            httponly=True,
            secure=True,
            samesite="lax",
            max_age=2592000,
        )
        return response


@router.get("/callback")
async def oauth_callback(request: Request, background_tasks: BackgroundTasks):
    async with db_manager.get_session() as session:
        code = request.query_params.get("code")
        if not code:
            raise HTTPException(400, "Unauthorized")

        token = exchange_code_for_token(code)
        user = get_user(token)
        if not user.get("id"):
            raise HTTPException(401, "Failed to fetch user")

        try:
            email = get_user_email(token, is_bearer=True)
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 403:
                raise HTTPException(
                    403,
                    "OAuth token lacks required scopes to fetch user email. "
                    "Please authorize with 'user:email' scope.",
                )
            else:
                raise HTTPException(500, "Failed to fetch user email")

        no_of_repos = user.get("public_repos", 0) + user.get(
            "total_private_repos", 0)

        user_id = await store_token(session,
                                    github_id=user["id"],
                                    username=user["login"],
                                    email=email,
                                    name=user.get("name", user["login"]),
                                    avatar_url=user.get("avatar_url", ""),
                                    followers=user.get("followers", 0),
                                    token=token,
                                    no_of_repos=no_of_repos,
                                    auth_mode="OAUTH",
                                    background_tasks=background_tasks)

        jwt_token = create_jwt_token({
            "user_id": user_id,
            "github_id": user["id"],
            "username": user["login"],
            "auth_mode": "OAUTH",
        })

        response = RedirectResponse(url=CLIENT_URL + "/dashboard")
        response.set_cookie(
            key=TOKEN_KEY,
            value=jwt_token,
            httponly=True,
            secure=True,
            samesite="lax",  # cross-site cookies not supported
            max_age=2592000,
        )
        return response


@router.post("/logout")
def logout():
    response = JSONResponse({"message": "Logged out Successfully"})
    response.delete_cookie(
        key=TOKEN_KEY,
        httponly=True,
        secure=True,
        samesite="none",
    )
    return response


@router.get("/user/profile")
async def get_user_profile(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")

    async with db_manager.get_session() as session:
        org_user = await session.execute(
            select(OrgUser).where(OrgUser.user_id == user.id))
        org_user = org_user.scalar_one_or_none()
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
        "created_at": user.created_at,
        "org_id": org_user.org_id if org_user else None,
        "org_name": org_user.org_name if org_user else None,
        "org_created_at": org_user.created_at if org_user else None
    }
