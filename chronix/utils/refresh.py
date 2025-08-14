import os
from datetime import date

from sqlalchemy import select

from chronix.logger import log
from chronix.models.stats import RepoDailyStats, UserDailyStats
from chronix.models.user import AuthMode, User
from chronix.services.git.github.github_api import (
    get_today_commits_with_diffs, get_today_repo_stats, get_user_repos)
from chronix.services.notification import create_notification_service
from chronix.utils.security import decrypt_token
from chronix.utils.summary import (parse_llm_summary_response,
                                   summarize_all_commits_repo_wise)


async def fill_daily_stats_for_user(user: User,
                                    session,
                                    target_date: date | None = None):
    target_date = target_date or date.today()
    notification_service = create_notification_service()
    token = (decrypt_token(user.access_token or "") if user.auth_mode
             == AuthMode.OAUTH else decrypt_token(user.pat_encrypted or ""))
    if not token:
        await notification_service.emit_error(
            f"Invalid token for user {user.name} {user.id}")
        return

    is_bearer = user.auth_mode == AuthMode.OAUTH

    existing_user_stats = await session.scalar(
        select(UserDailyStats).where(UserDailyStats.user_id == user.id,
                                     UserDailyStats.date == target_date))
    if existing_user_stats:
        log.info(
            f"UserDailyStats already exists for {user.name} {user.id}, skipping."
        )
        return

    try:
        repos = get_user_repos(token, is_bearer=is_bearer)
        if not repos:
            await notification_service.emit_error(
                f"Empty repo list for user {user.name} {user.id}")
            return
    except Exception as e:
        await notification_service.emit_error(
            f"Failed to fetch repos for user {user.name} {user.id}: {e}")
        return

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
                RepoDailyStats.date == target_date))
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
            stats = get_today_repo_stats(token, full_name, is_bearer=is_bearer)
            repo_stats_metadata.append({
                "full_name": full_name,
                "repo_name": repo["name"],
                "repo_url": repo["html_url"],
                "stats": stats
            })
        except Exception as e:
            await notification_service.emit_error(
                f"Failed to fetch stats for {full_name}: {e} {user.id} {user.name}"
            )
            continue

    if not any(commits_by_repo.values()):
        log.info(f"No commits found today for user {user.name}")
        return

    os.makedirs("output", exist_ok=True)
    output_path = f"output/{target_date}_{user.id}.txt"
    if os.path.exists(output_path):
        with open(output_path, encoding="utf-8") as f:
            repo_summary_text = f.read()
        log.info(f"Using cached summary for user {user.name} {user.id}")
    else:
        try:
            repo_summary_text = await summarize_all_commits_repo_wise(
                commits_by_repo, user_name=user.name, user_id=user.id)
            if repo_summary_text.startswith("```json"):
                repo_summary_text = repo_summary_text.strip("`").strip(
                    "json").strip()
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(repo_summary_text)
        except Exception as e:
            await notification_service.emit_error(
                f"LLM failure for user {user.name}: {e} {user.id}")
            return

    try:
        user_summary, repos_summary, suggestions, highlights, tomorrow_suggestions = parse_llm_summary_response(
            repo_summary_text)
    except Exception as e:
        await notification_service.emit_error(
            f"LLM response parsing failed for user {user.name}: {e} {user.id}")
        return

    for repo_meta in repo_stats_metadata:
        matched_summary = next((v for k, v in repos_summary.items()
                                if k.split("/")[-1] == repo_meta["repo_name"]),
                               None)
        if matched_summary:
            row = RepoDailyStats(user_id=user.id,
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
                f"Skipping repo {repo_meta['repo_name']} for user {user.name} due to missing LLM summary"
            )

    user_stats = UserDailyStats(
        user_id=user.id,
        date=target_date,
        summary_text=user_summary,
        suggestions=suggestions,
        highlights=highlights.get("user", ""),
        tomorrow_suggestions=", ".join(tomorrow_suggestions) if isinstance(
            tomorrow_suggestions, list) else tomorrow_suggestions)
    session.add(user_stats)
    await notification_service.emit(
        f"Daily stats updated for user {user.name} {user.id}")

    # Export summary to Google Sheets, Notion, or both, based on user preference
    try:
        export_pref = getattr(user, "export_summary_to", None)
        if export_pref:
            if export_pref.value in ("excel", "both"):
                from chronix.services.export.excel import ExcelExporter
                if user.gsheet_creds:
                    excel_exporter = ExcelExporter(user.gsheet_creds)
                    sheet_id = user.gsheet_id
                    sheet_id = excel_exporter.write_daily_summary(
                        sheet_id=sheet_id,
                        summary=user_summary,
                        target_date=target_date)
                    user.gsheet_id = sheet_id
                    await notification_service.emit(
                        f"Daily summary exported to Google Sheets for user {user.name} {user.id} in sheet {sheet_id}"
                    )
            if export_pref.value in ("notion", "both"):
                from chronix.services.export.notion import NotionExporter
                if user.notion_creds and user.notion_db_id:
                    notion_exporter = NotionExporter(user.notion_creds,
                                                     user.notion_db_id)
                    page_id = notion_exporter.write_daily_summary(
                        summary=user_summary, date=target_date)
                    await notification_service.emit(
                        f"Daily summary exported to Notion for user {user.name} {user.id} in page {page_id}"
                    )
    except Exception as e:
        log.exception(f"Export failed for user {user.name} {user.id}: {e}")
        await notification_service.emit_error(
            f"Export failed for user {user.name} {user.id}: {e}")
