from datetime import date

from fastapi import APIRouter
from sqlalchemy import select

from chronix.models.db import db_manager
from chronix.models.stats import RepoDailyStats, UserDailyStats
from chronix.models.user import AuthMode, User
from chronix.services.git.github.github_api import (
    get_today_commits_with_diffs, get_today_repo_stats, get_user_repos)
from chronix.utils.jwt import decode_jwt_token
from chronix.utils.summary import (parse_llm_summary_response,
                                   summarize_all_commits_repo_wise)
from chronix.services.notification import create_notification_service

router = APIRouter()


@router.post("/dev/refresh/daily_stats", tags=["dev"])
async def fill_daily_stats():
    async with db_manager.get_session() as session:
        stmt = select(User).where(
            User.auth_mode.in_([AuthMode.OAUTH, AuthMode.PAT]))
        result = await session.execute(stmt)
        users = result.scalars().all()

        for user in users:
            jwt_payload = (
    decode_jwt_token(user.access_token or "")
    if user.auth_mode == AuthMode.OAUTH
    else decode_jwt_token(user.pat_encrypted or "")
)

            token = user.access_token if user.auth_mode == AuthMode.OAUTH else user.pat_encrypted

            is_bearer = user.auth_mode == AuthMode.OAUTH
            if not jwt_payload or not token:
                notification_service = create_notification_service()
                await notification_service.emit_error(
                    f"Invalid token for user {user.id}: {user.name}")
                continue

            repos = get_user_repos(token, is_bearer=is_bearer)
            commits_by_repo = {}
            repo_stats_rows = []

            for repo in repos:
                full_name = repo.get("full_name")
                if not full_name:
                    continue

                # LLM Summary Inputs
                detailed_commits = get_today_commits_with_diffs(
                    token, full_name, is_bearer=is_bearer)
                commits_by_repo[full_name] = detailed_commits

                # Raw Repo Stats
                stats = get_today_repo_stats(token,
                                             full_name,
                                             is_bearer=is_bearer)

                repo_stats = RepoDailyStats(
                    id=f"{user.id}_{full_name}_{date.today().isoformat()}",
                    user_id=user.id,
                    repo_name=repo["name"],
                    repo_url=repo["html_url"],
                    date=date.today(),
                    summary_text=None,
                    **stats)
                repo_stats_rows.append(repo_stats)

            # LLM Summary (repo-wise summary text)
            repo_summary_text = await summarize_all_commits_repo_wise(
                commits_by_repo)
            user_summary, repos_summary, suggestions = await parse_llm_summary_response(
                repo_summary_text, user.id, user.name)

            for row in repo_stats_rows:
                row.summary_text = repos_summary.get(row.repo_name,
                                                     "No summary available.")
                session.add(row)

            # Save UserDailyStats
            user_summary = UserDailyStats(user_id=user.id,
                                          date=date.today(),
                                          summary_text=user_summary,
                                          suggestions=suggestions)
            session.add(user_summary)

        await session.commit()
