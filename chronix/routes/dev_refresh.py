import datetime
import os

from fastapi import APIRouter, BackgroundTasks, HTTPException
from sqlalchemy import select

from chronix.config import CSV_DIR
from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.user import AuthMode, User
from chronix.services.email.ops.email_ops import (send_monthly_summary_email,
                                                  send_weekly_summary_email)
from chronix.services.git.github.github_api import get_user, get_user_email
from chronix.services.notification import create_notification_service
from chronix.utils.auth import verify_pass_of_cron
from chronix.utils.misc import fetch_repo_stats, fetch_user_stats
from chronix.utils.refresh import fill_daily_stats_for_user
from chronix.utils.security import decrypt_token

router = APIRouter()


async def fill_daily_stats():
    async with db_manager.get_session() as session:
        stmt = select(User).where(
            User.auth_mode.in_([AuthMode.OAUTH, AuthMode.PAT]))
        result = await session.execute(stmt)
        users = result.scalars().all()

        for user in users:
            try:
                await fill_daily_stats_for_user(user, session)
            except Exception as e:
                log.exception(
                    f"Unexpected error for user {user.name} {user.id}: {e}")

        try:
            await session.commit()
        except Exception as e:
            log.exception(f"DB Commit Failed: {e}")


@router.get("/dev/refresh/daily_stats", tags=["dev"])
async def dev_refresh_daily_stats(background_tasks: BackgroundTasks,
                                  password: str):
    if not verify_pass_of_cron(password):
        raise HTTPException(status_code=401, detail="Unauthorized")

    log.info("Starting daily stats refresh")
    background_tasks.add_task(fill_daily_stats)
    return {"status": "Daily stats refresh started"}


async def fill_user_data():
    """Update user data if any of the tracked fields have changed"""
    async with db_manager.get_session() as session:
        notification_service = create_notification_service()
        stmt = select(User).where(
            User.auth_mode.in_([AuthMode.OAUTH, AuthMode.PAT]))
        result = await session.execute(stmt)
        users = result.scalars().all()

        updated_users = 0
        for user in users:
            try:
                token = (decrypt_token(user.access_token or "")
                         if user.auth_mode == AuthMode.OAUTH else
                         decrypt_token(user.pat_encrypted or ""))
                if not token:
                    await notification_service.emit_error(
                        f"Invalid token for user {user.name} {user.id}")
                    continue

                is_bearer = user.auth_mode == AuthMode.OAUTH
                try:
                    github_user = get_user(token, is_bearer)
                    if not github_user.get("id"):
                        await notification_service.emit_error(
                            f"Failed to fetch GitHub user data for {user.name} {user.id}"
                        )
                        continue

                    github_email = get_user_email(token, is_bearer)
                    new_no_of_repos = github_user.get(
                        "public_repos", 0) + github_user.get(
                            "total_private_repos", 0)
                    new_values = {
                        "github_id": github_user["id"],
                        "username": github_user["login"],
                        "name": github_user.get("name", github_user["login"]),
                        "avatar_url": github_user.get("avatar_url", ""),
                        "email": github_email,
                        "followers": github_user.get("followers", 0),
                        "no_of_repos": new_no_of_repos
                    }
                    changes = {}
                    current_values = {
                        "github_id": user.github_id,
                        "username": user.username,
                        "name": user.name,
                        "avatar_url": user.avatar_url,
                        "email": user.email,
                        "followers": user.followers,
                        "no_of_repos": user.no_of_repos
                    }

                    for field, new_value in new_values.items():
                        if current_values[field] != new_value:
                            changes[field] = {
                                "old": current_values[field],
                                "new": new_value
                            }
                    if changes:
                        for field, change in changes.items():
                            setattr(user, field, change["new"])

                        updated_users += 1
                        log.info(
                            f"Updated user {user.name} {user.id} with changes: {list(changes.keys())}"
                        )
                        await notification_service.emit(
                            f"User data updated for {user.name} {user.id}. Changed fields: {list(changes.keys())}"
                        )
                    else:
                        log.info(
                            f"No changes detected for user {user.name} {user.id}"
                        )

                except Exception as e:
                    await notification_service.emit_error(
                        f"Failed to fetch or process GitHub data for user {user.name} {user.id}: {e}"
                    )
                    continue

            except Exception as e:
                await notification_service.emit_error(
                    f"Unexpected error processing user {user.name} {user.id}: {e}"
                )
                continue

        try:
            await session.commit()
            log.info(
                f"User data refresh completed. Updated {updated_users} users.")
            await notification_service.emit(
                f"User data refresh completed successfully. Updated {updated_users} users."
            )
        except Exception as e:
            await notification_service.emit_error(
                f"Failed to commit user data changes: {e}")
            raise


@router.get("/dev/refresh/user", tags=["user"])
async def dev_refresh_user(background_tasks: BackgroundTasks, password: str):
    log.info("Starting user refresh")
    if not verify_pass_of_cron(password):
        return HTTPException(status_code=401, detail="Unauthorized")
    background_tasks.add_task(fill_user_data)
    return {"status": "User refresh started"}


@router.get("/weekly/email", tags=["user"])
async def weekly_email_report(background_tasks: BackgroundTasks,
                              password: str):
    log.info("Starting weekly email report")
    if not verify_pass_of_cron(password):
        return HTTPException(status_code=401, detail="Unauthorized")
    os.makedirs(CSV_DIR, exist_ok=True)
    async with db_manager.get_session() as session:
        stmt = select(User).where(
            User.auth_mode.in_([AuthMode.OAUTH, AuthMode.PAT]))
        result = await session.execute(stmt)
        users = result.scalars().all()
        notification_service = create_notification_service()
        start_of_week = datetime.datetime.now() - datetime.timedelta(
            days=datetime.datetime.now().weekday())
        end_of_week = start_of_week + datetime.timedelta(days=6)
        for user in users:
            user_email = user.email
            user_id = user.id
            user_name = user.name
            start_date = start_of_week
            end_date = end_of_week
            csv_dir = CSV_DIR
            user_stats = await fetch_user_stats(user_id, start_date, end_date,
                                                session)
            repo_stats = await fetch_repo_stats(user_id, start_date, end_date,
                                                session)

            if not user_stats or not repo_stats:
                log.info(
                    f"No stats found for user {user_name} {user_email} for the week."
                )
                await notification_service.emit(
                    f"No stats found for user {user_name} {user_email} for the week."
                )
                continue

            try:
                background_tasks.add_task(send_weekly_summary_email,
                                          user_email, user_name, csv_dir,
                                          user_stats, repo_stats)
            except Exception as e:
                log.exception(f"Failed to send weekly summary email: {e}")
                await notification_service.emit_error(
                    f"Failed to send weekly summary email: {e} for {user_email}"
                )
    return {"status": "Weekly email report generation started"}


@router.get("/monthly/email", tags=["user"])
async def monthly_email_report(background_tasks: BackgroundTasks,
                               password: str):
    log.info("Starting monthly email report")
    if not verify_pass_of_cron(password):
        return HTTPException(status_code=401, detail="Unauthorized")
    os.makedirs(CSV_DIR, exist_ok=True)
    async with db_manager.get_session() as session:
        stmt = select(User).where(
            User.auth_mode.in_([AuthMode.OAUTH, AuthMode.PAT]))
        result = await session.execute(stmt)
        users = result.scalars().all()
        notification_service = create_notification_service()
        start_of_month = datetime.datetime.now() - datetime.timedelta(
            days=datetime.datetime.now().day - 1)
        end_of_month = start_of_month + datetime.timedelta(days=31)
        for user in users:
            user_email = user.email
            user_id = user.id
            user_name = user.name
            start_date = start_of_month
            end_date = end_of_month
            csv_dir = CSV_DIR
            user_stats = await fetch_user_stats(user_id, start_date, end_date,
                                                session)
            repo_stats = await fetch_repo_stats(user_id, start_date, end_date,
                                                session)
            if not user_stats or not repo_stats:
                log.info(
                    f"No stats found for user {user_name} {user_email} for the month."
                )
                await notification_service.emit(
                    f"No stats found for user {user_name} {user_email} for the month."
                )
                continue

            try:
                background_tasks.add_task(send_monthly_summary_email,
                                          user_email, user_name, csv_dir,
                                          user_stats, repo_stats)
            except Exception as e:
                log.exception(f"Failed to send monthly summary email: {e}")
                await notification_service.emit_error(
                    f"Failed to send monthly summary email: {e} for {user_email}"
                )
    return {"status": "Monthly email report generation started"}
