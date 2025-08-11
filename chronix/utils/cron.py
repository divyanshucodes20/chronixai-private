# import atexit

# from apscheduler.schedulers.asyncio import AsyncIOScheduler
# from apscheduler.triggers.cron import CronTrigger

# from chronix.logger import log
# from chronix.routes.dev_refresh import fill_daily_stats, fill_user_data


# def start_cron_jobs():
#     scheduler = AsyncIOScheduler()

#     log.info("Starting scheduled jobs for daily stats and user data refresh")
#     scheduler.add_job(fill_daily_stats,
#                       CronTrigger(hour=23, minute=0),
#                       name="Daily Stats Filler")  # Runs daily at 11:00 PM
#     scheduler.add_job(fill_user_data,
#                       CronTrigger(hour=22, minute=0),
#                       name="User Data Refresher")  # Runs daily at 10:00 PM

#     scheduler.start()
#     atexit.register(lambda: scheduler.shutdown())
