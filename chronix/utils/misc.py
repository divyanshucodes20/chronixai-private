from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.logger import log
from chronix.models.user import AuthMode, User
from chronix.routes.signup_refresh import refresh_daily_stats_for_user_internal
from chronix.services.email.ops.email_ops import send_signup_email
from chronix.services.notification import create_notification_service
from chronix.utils.security import encrypt_token


async def store_token(session: AsyncSession,
                      github_id: int,
                      username: str,
                      email: str,
                      token: str,
                      background_tasks: BackgroundTasks,
                      name: str = "",
                      avatar_url: str = "",
                      followers: int = 0,
                      auth_mode: str = "OAUTH",
                      no_of_repos: int = 0) -> str:
    # return user_id if exists, else create new user then return user_id
    encrypted_token = encrypt_token(token)

    stmt = select(User).where(User.github_id == github_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if user:
        # Update
        if auth_mode == "OAUTH":
            user.access_token = encrypted_token
            user.auth_mode = AuthMode.OAUTH
        elif auth_mode == "PAT":
            user.pat_encrypted = encrypted_token
            user.auth_mode = AuthMode.PAT
        user.username = username
        user.email = email
        user.name = name
        user.avatar_url = avatar_url
        user.followers = followers
        user.no_of_repos = no_of_repos
    else:
        # Insert
        user = User(
            github_id=github_id,
            username=username,
            email=email,
            auth_mode=AuthMode[auth_mode],
            access_token=encrypted_token if auth_mode == "OAUTH" else None,
            pat_encrypted=encrypted_token if auth_mode == "PAT" else None,
            name=name,
            avatar_url=avatar_url,
            followers=followers,
            no_of_repos=no_of_repos)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        background_tasks.add_task(send_signup_email, user.email, user.name)
        await refresh_daily_stats_for_user_internal(user, session)
        notification_srv = create_notification_service()
        msg = f"New user {username} created with ID {user.id} and GitHub ID {github_id}. auth_mode: {auth_mode}"
        log.info(msg)
        await notification_srv.emit(msg)
        return user.id

    await session.commit()
    return user.id
