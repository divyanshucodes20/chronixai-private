import os
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.logger import log
from chronix.models.org import OrgRepoDailyStats, OrgUserDailyStats
from chronix.models.user import User
from chronix.services.git.github.org_api import (
    get_org_repos, get_today_org_commits_with_diffs, get_today_org_repo_stats)
from chronix.services.notification import create_notification_service
from chronix.utils.summary import (parse_llm_summary_response,
                                   summarize_all_commits_repo_wise)


async def fill_daily_stats_for_org(
    token: str,
    org_id: str,
    user_id: str,
    org_name: str,
    target_date: date,
    session: AsyncSession,
    repos: list[dict] | None = None,
):
    """
    Fill daily stats for an org user across all org repos.
    If `repos` is None, fetch all org repos automatically.
    Saves per-repo stats in OrgRepoDailyStats and aggregated stats in OrgUserDailyStats.
    """
    notification_service = create_notification_service()
    await notification_service.emit("Starting daily stats refresh")

    # Check if user-level stats already exist
    existing_user_stats = await session.scalar(
        select(OrgUserDailyStats).where(OrgUserDailyStats.org_id == org_id,
                                        OrgUserDailyStats.user_id == user_id,
                                        OrgUserDailyStats.date == target_date))
    if existing_user_stats:
        log.info(
            f"OrgUserDailyStats already exists for org {org_name} user {user_id}, skipping."
        )
        return

    user = await session.scalar(select(User).where(User.id == user_id))
    if not user:
        log.error(f"User not found: {user_id}")
        await notification_service.emit_error(f"User not found: {user_id}")
        return

    # Fetch org repos if not provided
    if repos is None:
        try:
            repos = await get_org_repos(token, org_name)
        except Exception as e:
            log.error(f"Failed to fetch org repos for {org_name}: {e}")
            await notification_service.emit_error(
                f"Failed to fetch org repos for {org_name}: {e}")
            return

    commits_by_repo = {}
    repo_stats_metadata = []

    for repo in repos:
        full_name = repo.get("full_name")
        if not full_name:
            continue

        existing_repo_stats = await session.scalar(
            select(OrgRepoDailyStats).where(
                OrgRepoDailyStats.user_id == user_id,
                OrgRepoDailyStats.repo_full_name == full_name,
                OrgRepoDailyStats.org_id == org_id,
                OrgRepoDailyStats.date == target_date))
        if existing_repo_stats:
            log.info(
                f"OrgRepoDailyStats already exists for repo {full_name}, skipping."
            )
            continue

        # Fetch detailed commits for today
        try:
            detailed_commits = await get_today_org_commits_with_diffs(
                token=token,
                full_repo_name=full_name,
                github_username=user.username,
                target_date=target_date)
            commits_by_repo[full_name] = detailed_commits
        except Exception as e:
            await notification_service.emit_error(
                f"Failed to fetch commits for repo {full_name}: {e}")
            continue

        # Fetch repo stats
        try:
            stats = await get_today_org_repo_stats(
                token=token,
                full_repo_name=full_name,
                github_username=user.username or "")
            repo_stats_metadata.append({
                "full_name": full_name,
                "repo_name": repo["name"],
                "repo_url": repo["html_url"],
                "stats": stats
            })
        except Exception as e:
            await notification_service.emit_error(
                f"Failed to fetch stats for repo {full_name}: {e} {user_id} {user.username or ''} org {org_name}"
            )
            continue

    if not any(commits_by_repo.values()):
        await notification_service.emit_error(
            f"No commits found for org {org_name} user {user_id} on {target_date}"
        )
        log.info(f"No commits found today for org {org_name} user {user_id}")
        return

    # Generate LLM summary
    os.makedirs("output", exist_ok=True)
    output_path = f"output/{target_date}_{user_id}_org.txt"
    if os.path.exists(output_path):
        with open(output_path, encoding="utf-8") as f:
            repo_summary_text = f.read()
        log.info(f"Using cached summary for org {org_name} user {user_id}")
    else:
        try:
            repo_summary_text = await summarize_all_commits_repo_wise(
                commits_by_repo,
                user_name=user.username or "",
                user_id=user_id,
                session=session)
            if repo_summary_text.startswith("```json"):
                repo_summary_text = repo_summary_text.strip("`").strip(
                    "json").strip()
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(repo_summary_text)
        except Exception as e:
            await notification_service.emit_error(
                f"LLM failure for org {org_name} user {user_id}: {e}")
            return

    # Parse LLM summary
    try:
        user_summary, repos_summary, suggestions, highlights, tomorrow_suggestions = parse_llm_summary_response(
            repo_summary_text)
    except Exception as e:
        await notification_service.emit_error(
            f"LLM response parsing failed for org {org_name} user {user_id}: {e}"
        )
        return

    # Insert per-repo stats
    for repo_meta in repo_stats_metadata:
        matched_summary = next((v for k, v in repos_summary.items()
                                if k.split("/")[-1] == repo_meta["repo_name"]),
                               None)
        if matched_summary:
            row = OrgRepoDailyStats(org_id=org_id,
                                    user_id=user_id,
                                    repo_name=repo_meta["repo_name"],
                                    repo_full_name=repo_meta["full_name"],
                                    repo_url=repo_meta["repo_url"],
                                    date=target_date,
                                    highlights=highlights.get(
                                        repo_meta["full_name"], ""),
                                    summary_text=matched_summary,
                                    **repo_meta["stats"])
            session.add(row)
        else:
            log.info(
                f"Skipping repo {repo_meta['repo_name']} due to missing LLM summary"
            )

    # Insert user-level aggregated stats
    user_stats = OrgUserDailyStats(
        org_id=org_id,
        user_id=user_id,
        date=target_date,
        summary_text=user_summary,
        suggestions=suggestions,
        highlights=highlights.get("user", ""),
        tomorrow_suggestions=", ".join(tomorrow_suggestions) if isinstance(
            tomorrow_suggestions, list) else tomorrow_suggestions)
    session.add(user_stats)
    await notification_service.emit(
        f"Daily stats updated for org {org_name} user {user_id}")
