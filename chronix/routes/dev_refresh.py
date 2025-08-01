import os
from datetime import date

from fastapi import APIRouter, BackgroundTasks
from sqlalchemy import select

from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.stats import RepoDailyStats, UserDailyStats
from chronix.models.user import AuthMode, User
from chronix.services.git.github.github_api import (
    get_today_commits_with_diffs, get_today_repo_stats, get_user_repos)
from chronix.services.notification import create_notification_service
from chronix.utils.misc import decrypt_token
from chronix.utils.summary import (parse_llm_summary_response,
                                   summarize_all_commits_repo_wise)

router = APIRouter()


async def fill_daily_stats():
    async with db_manager.get_session() as session:
        notification_service = create_notification_service()
        stmt = select(User).where(
            User.auth_mode.in_([AuthMode.OAUTH, AuthMode.PAT]))
        result = await session.execute(stmt)
        users = result.scalars().all()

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

                # Skip if already exists
                existing_user_stats = await session.scalar(
                    select(UserDailyStats).where(
                        UserDailyStats.user_id == user.id,
                        UserDailyStats.date == date.today()))
                if existing_user_stats:
                    log.info(
                        f"UserDailyStats already exists for {user.name} {user.id}, skipping."
                    )
                    continue

                try:
                    repos = get_user_repos(token, is_bearer=is_bearer)
                    if not repos:
                        await notification_service.emit_error(
                            f"Empty repo list for user {user.name} {user.id} - check token or permission"
                        )
                        continue
                except Exception as e:
                    await notification_service.emit_error(
                        f"Failed to fetch repos for user {user.name} {user.id}: {e}"
                    )
                    continue

                commits_by_repo = {}
                repo_stats_metadata = []

                for repo in repos:
                    full_name = repo.get("full_name")
                    if not full_name:
                        continue
                    existing_data = await session.scalar(
                        select(RepoDailyStats).where(
                            RepoDailyStats.user_id == user.id,
                            RepoDailyStats.repo_full_name == repo["full_name"],
                            RepoDailyStats.date == date.today()))
                    if existing_data:
                        log.info(
                            f"RepoDailyStats already exists for {user.name} {user.id} - {repo['full_name']}, skipping."
                        )
                        continue
                    try:
                        detailed_commits = get_today_commits_with_diffs(
                            token, full_name, is_bearer=is_bearer)
                        commits_by_repo[full_name] = detailed_commits
                    except Exception as e:
                        await notification_service.emit_error(
                            f"Repo not found or deleted: {full_name} for user {user.name} {user.id}: {e}"
                        )
                        continue

                    try:
                        stats = get_today_repo_stats(token,
                                                     full_name,
                                                     is_bearer=is_bearer)
                        repo_stats_metadata.append({
                            "full_name": full_name,
                            "repo_name": repo["name"],
                            "repo_url": repo["html_url"],
                            "stats": stats
                        })
                    except Exception as e:
                        await notification_service.emit_error(
                            f"Failed to fetch stats for {full_name}: {e} "
                            f"{user.id} {user.name}")
                        continue

                if not any(commits_by_repo.values()):
                    log.info(f"No commits found today for user {user.name}")
                    continue

                os.makedirs("output", exist_ok=True)
                output_path = f"output/{date.today()}_{user.id}.txt"
                if os.path.exists(output_path):
                    with open(output_path, encoding="utf-8") as f:
                        repo_summary_text = f.read()
                    log.info(
                        f"Using cached summary for user {user.name} {user.id}")
                else:
                    try:
                        repo_summary_text = await summarize_all_commits_repo_wise(
                            commits_by_repo,
                            user_name=user.name,
                            user_id=user.id)
                        if repo_summary_text.startswith("```json"):
                            repo_summary_text = repo_summary_text.strip(
                                "`").strip("json").strip()
                        with open(output_path, "w", encoding="utf-8") as f:
                            f.write(repo_summary_text)
                    except Exception as e:
                        await notification_service.emit_error(
                            f"LLM failure for user {user.name}: {e} {user.id}")
                        continue

                try:
                    user_summary, repos_summary, suggestions, highlights = parse_llm_summary_response(
                        repo_summary_text)
                except Exception as e:
                    await notification_service.emit_error(
                        f"LLM response parsing failed for user {user.name}: {e} {user.id}"
                    )
                    continue

                for repo_meta in repo_stats_metadata:
                    matched_summary = next(
                        (v for k, v in repos_summary.items()
                         if k.split("/")[-1] == repo_meta["repo_name"]), None)
                    if matched_summary:
                        row = RepoDailyStats(
                            user_id=user.id,
                            repo_name=repo_meta["repo_name"],
                            repo_full_name=repo_meta["full_name"],
                            repo_url=repo_meta["repo_url"],
                            date=date.today(),
                            highlights=highlights.get(repo_meta["full_name"],
                                                      ""),
                            summary_text=matched_summary,
                            **repo_meta["stats"])
                        session.add(row)
                    else:
                        log.info(
                            f"Skipping repo {repo_meta['repo_name']} for user {user.name} due to missing LLM summary"
                        )

                user_stats = UserDailyStats(user_id=user.id,
                                            date=date.today(),
                                            summary_text=user_summary,
                                            suggestions=suggestions,
                                            highlights=highlights.get(
                                                "user", ""))
                session.add(user_stats)
                await notification_service.emit(
                    f"Daily stats updated for user {user.name} {user.id}")
            except Exception as e:
                await notification_service.emit_error(
                    f"Unexpected error for user {user.name} {user.id}: {e}")
                continue

        try:
            await session.commit()
        except Exception as e:
            await notification_service.emit_error(f"DB Commit Failed: {e}")


@router.post("/dev/refresh/daily_stats", tags=["dev"])
async def dev_refresh_daily_stats(background_tasks: BackgroundTasks):
    log.info("Starting daily stats refresh")
    background_tasks.add_task(fill_daily_stats)
    return {"status": "Daily stats refresh started"}
