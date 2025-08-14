from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from chronix.logger import log
from chronix.models.user import User
from chronix.services.notification import create_notification_service
from chronix.utils.refresh import fill_daily_stats_for_user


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
        await notification_service.emit(
            f"Failed to refresh daily stats for user {user.name}:{user.id} {e}"
        )
        raise
