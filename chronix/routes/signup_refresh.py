from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from chronix.logger import log
from chronix.models.db import db_manager
from chronix.services.notification import create_notification_service
from chronix.utils.auth import get_current_user
from chronix.utils.misc import verify_pass_of_cron
from chronix.utils.refresh import fill_daily_stats_for_user

router = APIRouter()


@router.post("/dev/collect/daily_stats/{user_id}", tags=["dev"])
async def collect_daily_stats_for_user(user_id: str,
                                       background_tasks: BackgroundTasks,
                                       password: str = None):

   if not verify_pass_of_cron(password):
       raise HTTPException(status_code=401, detail="Unauthorized")

   background_tasks.add_task(fill_daily_stats_for_user, user_id)
   return {"status": f"Daily stats collection started for user {user_id}"}


async def refresh_daily_stats_for_user(user_id: str,
                                       background_tasks: BackgroundTasks,
                                       user=Depends(get_current_user)):
    if user.id != user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to user stats")
    notification_service = create_notification_service()
    async with db_manager.get_session() as session:
        try:
            await fill_daily_stats_for_user(user, session)
            await session.commit()
            log.info(f"Daily stats refreshed for user {user.name} {user.id}")
            background_tasks.add_task(
                notification_service.emit,
                f"Daily stats collected for user {user.name} {user.id}")
            return {"message": "Daily stats collected successfully"}
        except Exception as e:
            log.error(
                f"Failed to refresh daily stats for user {user.name}: {e}")
            background_tasks.add_task(
                notification_service.emit,
                f"Failed to refresh daily stats for user {user.name}: {e}")
            raise HTTPException(status_code=500, detail=str(e))
