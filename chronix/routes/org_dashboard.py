import json
from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from chronix.config import REDIS_TTL
from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.org import OrgRepoDailyStats, OrgUser, OrgUserDailyStats
from chronix.utils.auth import get_current_org_user
from redis_client import redis_client

router = APIRouter()


class OrgUserStatsResponse(BaseModel):
    org_id: str
    user_id: str
    date: date_type
    total_commits: int
    lines_added: int
    lines_deleted: int
    files_added: int
    files_deleted: int
    files_modified: int
    files_changed: int
    summary: str | None
    highlights: list[str] | None
    suggestions: list[dict] | None
    tomorrow_suggestions: list[str] | None


@router.get("/org/{org_id}/stats", response_model=OrgUserStatsResponse)
async def get_org_user_stats(
        org_id: str,
        date: date_type = Query(...),
        current_org_user: OrgUser = Depends(get_current_org_user),
):
    """
    current_org_user is the OrgUser object returned by get_current_org_user
    (auth + org membership already validated here).
    """
    if current_org_user.org_id != org_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to org stats")

    cache_key = f"org_stats:{org_id}:{current_org_user.user_id}:{date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get from Redis, falling back to DB: {e}")

    if cached:
        return OrgUserStatsResponse(**json.loads(cached))

    async with db_manager.get_session() as session:
        repo_stmt = select(OrgRepoDailyStats).where(
            OrgRepoDailyStats.org_id == org_id,
            OrgRepoDailyStats.user_id == current_org_user.user_id,
            OrgRepoDailyStats.date == date)
        repo_result = await session.execute(repo_stmt)
        repo_stats = repo_result.scalars().all()

        if not repo_stats:
            resp = OrgUserStatsResponse(org_id=org_id,
                                        user_id=current_org_user.user_id,
                                        date=date,
                                        total_commits=0,
                                        lines_added=0,
                                        lines_deleted=0,
                                        files_modified=0,
                                        files_changed=0,
                                        files_added=0,
                                        files_deleted=0,
                                        summary=None,
                                        highlights=None,
                                        suggestions=None,
                                        tomorrow_suggestions=None)
            if redis_client:
                redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
            return resp

        total_commits = sum(r.commits for r in repo_stats)
        lines_added = sum(r.lines_added for r in repo_stats)
        lines_deleted = sum(r.lines_deleted for r in repo_stats)
        files_changed = sum(r.files_changed for r in repo_stats)
        files_added = sum(r.files_added for r in repo_stats)
        files_deleted = sum(r.files_deleted for r in repo_stats)
        files_modified = sum(r.files_changed + r.files_added + r.files_deleted
                             for r in repo_stats)

        user_stmt = select(OrgUserDailyStats).where(
            OrgUserDailyStats.org_id == org_id,
            OrgUserDailyStats.user_id == current_org_user.user_id,
            OrgUserDailyStats.date == date)
        user_res = await session.execute(user_stmt)
        user_stats = user_res.scalar_one_or_none()

        resp = OrgUserStatsResponse(
            org_id=org_id,
            user_id=current_org_user.user_id,
            date=date,
            total_commits=total_commits,
            lines_added=lines_added,
            lines_deleted=lines_deleted,
            files_modified=files_modified,
            files_changed=files_changed,
            files_added=files_added,
            files_deleted=files_deleted,
            summary=user_stats.summary_text if user_stats else None,
            highlights=user_stats.highlights.split(", ")
            if user_stats and user_stats.highlights else None,
            suggestions=user_stats.suggestions if user_stats else None,
            tomorrow_suggestions=user_stats.tomorrow_suggestions.split(", ")
            if user_stats and user_stats.tomorrow_suggestions else None,
        )

        if redis_client:
            redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)

        return resp
