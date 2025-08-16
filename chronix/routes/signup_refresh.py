from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from chronix.logger import log
from chronix.models.user import User
from chronix.services.notification import create_notification_service
from chronix.utils.org_refresh import fill_daily_stats_for_org
from chronix.utils.refresh import fill_daily_stats_for_user
from chronix.utils.security import decrypt_token


async def refresh_daily_stats_for_user_internal(user: User,
                                                session: AsyncSession):
    notification_service = create_notification_service()
    try:
        yesterday = date.today() - timedelta(days=1)
        await fill_daily_stats_for_user(user, session, yesterday)
        await session.commit()
        log.info(f"Daily stats refreshed for user {user.name} {user.id}")
        await notification_service.emit(
            f"Daily stats collected for user {user.name} {user.id}")
    except Exception as e:
        log.error(f"Failed to refresh daily stats for user {user.name}: {e}")
        await notification_service.emit_error(
            f"Failed to refresh daily stats for user {user.name}:{user.id} {e}"
        )
        raise


async def refresh_daily_stats_for_org_internal(org_id: str, user_id: str,
                                               session: AsyncSession,
                                               org_name: str,
                                               encrypted_pat: str,
                                               repos: list[dict]):
    notification_service = create_notification_service()
    try:
        target_date = date.today() - timedelta(days=1)
        token = decrypt_token(encrypted_pat)
        if not token:
            await notification_service.emit_error(
                f"Invalid org PAT for {org_name}")
            return

        await fill_daily_stats_for_org(token=token,
                                       org_id=org_id,
                                       user_id=user_id,
                                       repos=repos,
                                       org_name=org_name,
                                       target_date=target_date,
                                       session=session)

        await session.commit()
        log.info(f"Daily stats refreshed for org {org_name} user_id={user_id}")
        await notification_service.emit(
            f"Daily stats collected for org={org_name} user_id={user_id}")

    except Exception as e:
        log.error(f"Failed to refresh org stats: {e}")
        await notification_service.emit_error(
            f"Failed to refresh org stats for {org_name}: {e}")
        raise
