import datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException
from sqlalchemy import select

from chronix.config import CSV_DIR
from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.org import OrgUser
from chronix.models.user import User
from chronix.services.email.ops.org_email_ops import (
    send_monthly_org_summary_email, send_weekly_org_summary_email)
from chronix.services.notification import create_notification_service
from chronix.utils.auth import verify_pass_of_cron
from chronix.utils.misc import (fetch_org_repo_stats, fetch_org_user_stats,
                                get_previous_month_range)
from chronix.utils.org_refresh import fill_daily_stats_for_org
from chronix.utils.security import decrypt_token

router = APIRouter()


async def fill_org_daily_stats():
    """
    Fetch all OrgUser rows and generate daily stats for each user in their org.
    """
    notification_service = create_notification_service()
    async with db_manager.get_session() as session:
        stmt = select(OrgUser)
        result = await session.execute(stmt)
        org_users = result.scalars().all()

        for org_user in org_users:
            user_id = org_user.user_id
            org_id = org_user.org_id
            org_name = org_user.org_name
            try:

                token = decrypt_token(org_user.pat_encrypted or "")
                if not token:
                    log.warning(
                        f"Skipping user {org_user.org_name} {org_user.id} due to invalid token"
                    )
                    await notification_service.emit_error(
                        f"Skipping user {org_user.org_name} {org_user.id} due to invalid token"
                    )
                    continue

                await fill_daily_stats_for_org(
                    token=token,
                    org_id=org_id,
                    user_id=user_id,
                    org_name=org_name,
                    target_date=datetime.date.today(),
                    session=session,
                )

            except Exception as e:
                await notification_service.emit_error(
                    f"Unexpected error for org {org_name} user {user_id}: {e}")
                log.exception(
                    f"Unexpected error for org {org_name} user {user_id}: {e}")

        try:
            await session.commit()
        except Exception as e:
            await notification_service.emit_error(f"DB Commit Failed: {e}")
            log.exception(
                f"DB Commit Failed: {e} for org {org_name} user {user_id}")


@router.get("/dev/refresh/org/daily_stats", tags=["dev"])
async def dev_refresh_org_daily_stats(background_tasks: BackgroundTasks,
                                      password: str):
    if not verify_pass_of_cron(password):
        raise HTTPException(status_code=401, detail="Unauthorized")

    log.info("Starting org daily stats refresh")
    background_tasks.add_task(fill_org_daily_stats)
    return {"status": "Org daily stats refresh started"}


async def run_weekly_org_email(session, notification_service):
    start_of_week = datetime.datetime.now() - datetime.timedelta(
        days=datetime.datetime.now().weekday() + 7)
    end_of_week = start_of_week + datetime.timedelta(days=6)

    stmt = select(OrgUser)
    result = await session.execute(stmt)
    orgs = result.scalars().all()

    for org in orgs:
        user_stmt = select(User).where(User.id == org.user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalars().first()

        if not user:
            await notification_service.emit_error(
                f"User not found for org {org.org_name}")
            continue

        user_stats = await fetch_org_user_stats(org_id=org.org_id,
                                                start_date=start_of_week,
                                                end_date=end_of_week,
                                                session=session,
                                                user_id=user.id)
        repo_stats = await fetch_org_repo_stats(org_id=org.org_id,
                                                start_date=start_of_week,
                                                end_date=end_of_week,
                                                session=session,
                                                user_id=user.id)

        if not user_stats or not repo_stats:
            log.info(
                f"[DEBUG] org={org.org_name} user={user.email} user_stats_len={len(user_stats)} repo_stats_len={len(repo_stats)}"
            )
            await notification_service.emit(
                f"No stats found for org {org.org_name}")
            continue
        log.info(f"Sending weekly summary email to {user.email}")
        await notification_service.emit(
            f"Sending weekly summary email to {user.email}")

        send_weekly_org_summary_email(org_email=user.email,
                                      org_name=org.org_name,
                                      csv_dir=CSV_DIR,
                                      user_name=user.name,
                                      repo_stats=repo_stats,
                                      user_stats=user_stats)


async def run_monthly_org_email(session, notification_service):
    start_of_month, end_of_month = get_previous_month_range()

    stmt = select(OrgUser)
    result = await session.execute(stmt)
    orgs = result.scalars().all()

    for org in orgs:
        user_stmt = select(User).where(User.id == org.user_id)
        user_result = await session.execute(user_stmt)
        user = user_result.scalars().first()

        if not user:
            await notification_service.emit_error(
                f"User not found for org {org.org_name}")
            continue

        user_stats = await fetch_org_user_stats(org_id=org.org_id,
                                                start_date=start_of_month,
                                                end_date=end_of_month,
                                                session=session,
                                                user_id=user.id)
        repo_stats = await fetch_org_repo_stats(org_id=org.org_id,
                                                start_date=start_of_month,
                                                end_date=end_of_month,
                                                session=session,
                                                user_id=user.id)

        if not user_stats or not repo_stats:
            log.info(
                f"[DEBUG] org={org.org_name} user={user.email} user_stats_len={len(user_stats)} repo_stats_len={len(repo_stats)}"
            )
            await notification_service.emit(
                f"No stats found for org {org.org_name}")
            continue
        log.info(f"Sending monthly summary email to {user.email}")
        await notification_service.emit(
            f"Sending monthly summary email to {user.email}")

        send_monthly_org_summary_email(org_email=user.email,
                                       org_name=org.org_name,
                                       csv_dir=CSV_DIR,
                                       user_name=user.name,
                                       repo_stats=repo_stats,
                                       user_stats=user_stats)


@router.get("/weekly/org/email", tags=["org"])
async def weekly_org_email_report(background_tasks: BackgroundTasks,
                                  password: str):
    if not verify_pass_of_cron(password):
        raise HTTPException(status_code=401, detail="Unauthorized")

    notification_service = create_notification_service()
    async with db_manager.get_session() as session:
        background_tasks.add_task(run_weekly_org_email, session,
                                  notification_service)

    return {"status": "Weekly org email report scheduled"}


@router.get("/monthly/org/email", tags=["org"])
async def monthly_org_email_report(background_tasks: BackgroundTasks,
                                   password: str):
    if not verify_pass_of_cron(password):
        raise HTTPException(status_code=401, detail="Unauthorized")

    notification_service = create_notification_service()
    async with db_manager.get_session() as session:
        background_tasks.add_task(run_monthly_org_email, session,
                                  notification_service)

    return {"status": "Monthly org email report scheduled"}
