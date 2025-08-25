import json
from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from chronix.config import REDIS_TTL
from chronix.logger import log
from chronix.models import RepoDailyStats, UserDailyStats
from chronix.models.db import db_manager
from chronix.utils.auth import get_current_user
from redis_client import redis_client


class UserStatsQuery(BaseModel):
    user_id: str
    date: date_type


class UserStatsResponse(BaseModel):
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


class UserTimeFrameStatsResponse(BaseModel):
    user_id: str
    total_commits: int
    lines_added: int
    lines_deleted: int
    files_added: int
    files_deleted: int
    files_modified: int
    files_changed: int


class UserTimeFrameRequest(BaseModel):
    user_id: str
    start_date: date_type
    end_date: date_type


router = APIRouter()


@router.get("/user/stats", response_model=UserStatsResponse)
async def get_user_stats(
        user_id: str = Query(...),
        date: date_type = Query(...),
        current_user=Depends(get_current_user),
):
    if current_user.id != user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to user stats")

    cache_key = f"user_stats:{user_id}:{date}"
    cached = None

    # Try reading from Redis if available
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get from Redis, falling back to DB: {e}")

    if cached:
        data = json.loads(cached)
        return UserStatsResponse(**data)

    # Fetch from database
    async with db_manager.get_session() as session:
        repo_stmt = select(RepoDailyStats).where(
            RepoDailyStats.user_id == user_id, RepoDailyStats.date == date)
        repo_result = await session.execute(repo_stmt)
        repo_stats = repo_result.scalars().all()

        if not repo_stats:
            resp = UserStatsResponse(user_id=user_id,
                                     date=date,
                                     total_commits=0,
                                     lines_added=0,
                                     lines_deleted=0,
                                     files_added=0,
                                     files_deleted=0,
                                     files_modified=0,
                                     files_changed=0,
                                     summary=None,
                                     highlights=None,
                                     suggestions=None,
                                     tomorrow_suggestions=None)
            if redis_client:
                try:
                    redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
                except Exception as e:
                    log.warning(f"Failed to set Redis cache: {e}")
            return resp

        total_commits = sum(r.commits for r in repo_stats)
        lines_added = sum(r.lines_added for r in repo_stats)
        lines_deleted = sum(r.lines_deleted for r in repo_stats)
        files_changed = sum(r.files_changed for r in repo_stats)
        files_added = sum(r.files_added for r in repo_stats)
        files_deleted = sum(r.files_deleted for r in repo_stats)
        files_modified = sum(r.files_added + r.files_deleted + r.files_changed
                             for r in repo_stats)

        user_stmt = select(UserDailyStats).where(
            UserDailyStats.user_id == user_id, UserDailyStats.date == date)
        user_result = await session.execute(user_stmt)
        user_stats = user_result.scalar_one_or_none()

        highlights = None
        if user_stats and user_stats.highlights:
            highlights = user_stats.highlights.split(", ")

        tomorrow_suggestions = None
        if user_stats and user_stats.tomorrow_suggestions:
            tomorrow_suggestions = user_stats.tomorrow_suggestions.split(", ")

        resp = UserStatsResponse(
            user_id=user_id,
            date=date,
            total_commits=total_commits,
            lines_added=lines_added,
            lines_deleted=lines_deleted,
            files_modified=files_modified,
            files_added=files_added,
            files_deleted=files_deleted,
            files_changed=files_changed,
            summary=user_stats.summary_text if user_stats else None,
            highlights=highlights,
            suggestions=user_stats.suggestions if user_stats else None,
            tomorrow_suggestions=tomorrow_suggestions)

        # Try writing to Redis cache if available
        if redis_client:
            try:
                redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
            except Exception as e:
                log.warning(f"Failed to set Redis cache: {e}")

        return resp


# Invalidate cache when new data is inserted
def invalidate_user_stats_cache(user_id, date):
    cache_key = f"user_stats:{user_id}:{date}"
    if redis_client:
        try:
            redis_client.delete(cache_key)
        except Exception as e:
            log.warning(f"Failed to delete Redis cache: {e}")


@router.post("/user/timeframe", response_model=UserTimeFrameStatsResponse)
async def get_user_timeframe_stats(request: UserTimeFrameRequest,
                                   current_user=Depends(get_current_user)):
    if current_user.id != request.user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to user stats")
    user_id = request.user_id
    start_date = request.start_date
    end_date = request.end_date
    cache_key = f"user_timeframe_stats:{user_id}:{start_date}:{end_date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get from Redis: {e}")
    if cached:
        data = json.loads(cached)
        return UserTimeFrameStatsResponse(**data)
    async with db_manager.get_session() as session:
        stmt = select(RepoDailyStats).where(
            RepoDailyStats.user_id == user_id,
            RepoDailyStats.date.between(start_date, end_date))
        result = await session.execute(stmt)
        stats = result.scalars().all()
    if not stats:
        resp = UserTimeFrameStatsResponse(
            user_id=user_id,
            total_commits=0,
            lines_added=0,
            lines_deleted=0,
            files_modified=0,
            files_added=0,
            files_deleted=0,
            files_changed=0,
        )
        if redis_client:
            try:
                redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
            except Exception as e:
                log.warning(f"Failed to set Redis cache: {e}")
        return resp
    total_commits = sum(getattr(s, 'commits', 0) for s in stats)
    lines_added = sum(getattr(s, 'lines_added', 0) for s in stats)
    lines_deleted = sum(getattr(s, 'lines_deleted', 0) for s in stats)
    files_modified = sum(
        getattr(s, 'files_changed', 0) + getattr(s, 'files_added', 0) +
        getattr(s, 'files_deleted', 0) for s in stats)
    files_added = sum(getattr(s, 'files_added', 0) for s in stats)
    files_deleted = sum(getattr(s, 'files_deleted', 0) for s in stats)
    files_changed = sum(getattr(s, 'files_changed', 0) for s in stats)
    resp = UserTimeFrameStatsResponse(
        user_id=user_id,
        total_commits=total_commits,
        lines_added=lines_added,
        lines_deleted=lines_deleted,
        files_modified=files_modified,
        files_added=files_added,
        files_deleted=files_deleted,
        files_changed=files_changed,
    )
    if redis_client:
        try:
            redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
        except Exception as e:
            log.warning(f"Failed to set Redis cache: {e}")
    return resp
