import atexit

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from chronix.logger import log
from chronix.routes.dev_refresh import fill_daily_stats, fill_user_data


def start_cron_jobs():
    scheduler = AsyncIOScheduler()

    log.info("Starting scheduled jobs for daily stats and user data refresh")
    scheduler.add_job(fill_daily_stats,
                      CronTrigger(hour=0, minute=0),
                      name="Daily Stats Filler")
    scheduler.add_job(fill_user_data,
                      CronTrigger(hour=1, minute=0),
                      name="User Data Refresher")

    scheduler.start()
    atexit.register(lambda: scheduler.shutdown())
