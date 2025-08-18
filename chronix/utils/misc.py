from datetime import date, timedelta

from fastapi import BackgroundTasks
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.logger import log
from chronix.models.org import OrgRepoDailyStats, OrgUserDailyStats
from chronix.models.stats import RepoDailyStats, UserDailyStats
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


async def fetch_user_stats(user_id, start_date, end_date, session):
    stmt = select(UserDailyStats).where(
        and_(UserDailyStats.user_id == user_id, UserDailyStats.date
             >= start_date, UserDailyStats.date <= end_date))
    result = await session.execute(stmt)
    return result.scalars().all()


async def fetch_repo_stats(user_id, start_date, end_date, session):
    stmt = select(RepoDailyStats).where(
        and_(RepoDailyStats.user_id == user_id, RepoDailyStats.date
             >= start_date, RepoDailyStats.date <= end_date))
    result = await session.execute(stmt)
    return result.scalars().all()


async def fetch_org_user_stats(org_id: str, start_date, end_date, session,
                               user_id: str):
    stmt = select(OrgUserDailyStats).where(
        OrgUserDailyStats.org_id == org_id, OrgUserDailyStats.date
        >= start_date, OrgUserDailyStats.date <= end_date,
        OrgUserDailyStats.user_id == user_id)
    result = await session.execute(stmt)
    return result.scalars().all()


async def fetch_org_repo_stats(org_id: str, start_date, end_date, session,
                               user_id: str):
    stmt = select(OrgRepoDailyStats).where(
        OrgRepoDailyStats.org_id == org_id, OrgRepoDailyStats.date
        >= start_date, OrgRepoDailyStats.date <= end_date,
        OrgRepoDailyStats.user_id == user_id)
    result = await session.execute(stmt)
    return result.scalars().all()


def get_previous_month_range() -> tuple[date, date]:
    today = date.today()
    first_of_current_month = today.replace(day=1)
    last_day_previous_month = first_of_current_month - timedelta(days=1)
    first_day_previous_month = last_day_previous_month.replace(day=1)
    return first_day_previous_month, last_day_previous_month
