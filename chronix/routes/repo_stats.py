import json
from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from chronix.config import REDIS_TTL
from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.stats import RepoDailyStats
from chronix.utils.auth import get_current_user
from redis_client import redis_client


class RepoStatsResponse(BaseModel):
    user_id: str
    repo_name: str
    repo_full_name: str
    repo_url: str
    date: date_type
    commits: int
    lines_added: int
    lines_deleted: int
    files_changed: int
    files_added: int
    files_deleted: int
    summary_text: str | None
    highlights: list[str] | None


class AllReposResponse(BaseModel):
    repo_name: str
    repo_full_name: str
    repo_url: str
    commits: int
    lines_added: int
    lines_deleted: int
    files_changed: int
    files_added: int
    files_deleted: int


class TimeFrameAllReposResponse(BaseModel):
    user_id: str
    repo_name: str
    repo_full_name: str
    repo_url: str
    commits: int
    lines_added: int
    lines_deleted: int
    files_changed: int
    files_added: int
    files_deleted: int


class TimeFrameAllRepoRequest(BaseModel):
    user_id: str
    start_date: date_type
    end_date: date_type


class TimeFrameRepoStatsResponse(BaseModel):
    user_id: str
    repo_name: str
    repo_full_name: str
    repo_url: str
    commits: int
    lines_added: int
    lines_deleted: int
    files_changed: int
    files_added: int
    files_deleted: int


class TimeFrameRepoStatsRequest(BaseModel):
    user_id: str
    repo_full_name: str
    repo_url: str
    start_date: date_type
    end_date: date_type


router = APIRouter()


@router.get("/repo/stats", response_model=RepoStatsResponse)
async def get_repo_stats(
        user_id: str = Query(...),
        repo_full_name: str = Query(...),
        date: date_type = Query(...),
        repo_url: str = Query(...),
        current_user=Depends(get_current_user),
):
    if current_user.id != user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to repo stats")

    cache_key = f"repo_stats:{user_id}:{repo_full_name}:{date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get Redis cache: {e}")

    if cached:
        data = json.loads(cached)
        return RepoStatsResponse(**data)

    async with db_manager.get_session() as session:
        stmt = select(RepoDailyStats).where(
            RepoDailyStats.user_id == user_id,
            RepoDailyStats.repo_full_name == repo_full_name,
            RepoDailyStats.date == date, RepoDailyStats.repo_url == repo_url)
        result = await session.execute(stmt)
        repo_stats = result.scalar_one_or_none()

        if not repo_stats:
            resp = RepoStatsResponse(user_id=user_id,
                                     repo_name=repo_full_name.split("/")[-1],
                                     repo_full_name=repo_full_name,
                                     repo_url=repo_url,
                                     date=date,
                                     commits=0,
                                     lines_added=0,
                                     lines_deleted=0,
                                     files_changed=0,
                                     files_added=0,
                                     files_deleted=0,
                                     summary_text=None,
                                     highlights=None)
            if redis_client:
                try:
                    redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
                except Exception as e:
                    log.warning(f"Failed to set Redis cache: {e}")
            return resp

        highlights = repo_stats.highlights.split(
            ", ") if repo_stats.highlights else None
        resp = RepoStatsResponse(user_id=repo_stats.user_id,
                                 repo_name=repo_stats.repo_name,
                                 repo_full_name=repo_stats.repo_full_name,
                                 repo_url=repo_stats.repo_url,
                                 date=repo_stats.date,
                                 commits=repo_stats.commits,
                                 lines_added=repo_stats.lines_added,
                                 lines_deleted=repo_stats.lines_deleted,
                                 files_changed=repo_stats.files_changed,
                                 files_added=repo_stats.files_added,
                                 files_deleted=repo_stats.files_deleted,
                                 summary_text=repo_stats.summary_text,
                                 highlights=highlights)
        if redis_client:
            try:
                redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
            except Exception as e:
                log.warning(f"Failed to set Redis cache: {e}")
        return resp


@router.get("/all/repos", response_model=list[AllReposResponse])
async def get_top_repos(
        current_user=Depends(get_current_user),
        user_id: str = Query(...),
        date: date_type = Query(...),
):
    if current_user.id != user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to top repos")

    cache_key = f"repo_stats_all:{user_id}:{date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get Redis cache: {e}")

    if cached:
        data = json.loads(cached)
        return [AllReposResponse(**repo) for repo in data]

    async with db_manager.get_session() as session:
        activity_score = (RepoDailyStats.commits + RepoDailyStats.lines_added +
                          RepoDailyStats.lines_deleted +
                          RepoDailyStats.files_changed +
                          RepoDailyStats.files_added +
                          RepoDailyStats.files_deleted)

        stmt = select(RepoDailyStats).where(
            RepoDailyStats.user_id == current_user.id,
            RepoDailyStats.date == date).order_by(
                activity_score.desc()).with_only_columns(
                    RepoDailyStats.repo_name,
                    RepoDailyStats.repo_full_name,
                    RepoDailyStats.repo_url,
                    RepoDailyStats.commits,
                    RepoDailyStats.lines_added,
                    RepoDailyStats.lines_deleted,
                    RepoDailyStats.files_changed,
                    RepoDailyStats.files_added,
                    RepoDailyStats.files_deleted,
                )

        result = await session.execute(stmt)
        top_repos = result.all()

    if not top_repos:
        if redis_client:
            try:
                redis_client.set(cache_key, json.dumps([]), ex=REDIS_TTL)
            except Exception as e:
                log.warning(f"Failed to set Redis cache: {e}")
        return []

    response_repos = [
        AllReposResponse(
            repo_name=repo.repo_name,
            repo_full_name=repo.repo_full_name,
            repo_url=repo.repo_url,
            commits=repo.commits,
            lines_added=repo.lines_added,
            lines_deleted=repo.lines_deleted,
            files_changed=repo.files_changed,
            files_added=repo.files_added,
            files_deleted=repo.files_deleted,
        ) for repo in top_repos
    ]

    if redis_client:
        try:
            redis_client.set(cache_key,
                             json.dumps([r.dict() for r in response_repos]),
                             ex=REDIS_TTL)
        except Exception as e:
            log.warning(f"Failed to set Redis cache: {e}")

    return response_repos


# Utility to invalidate all user_stats and repo_stats keys for a user
def invalidate_all_user_repo_stats_cache(user_id):
    if not redis_client:
        return
    try:
        for key in redis_client.scan_iter(f"user_stats:{user_id}:*"):
            redis_client.delete(key)
        for key in redis_client.scan_iter(f"repo_stats:{user_id}:*"):
            redis_client.delete(key)
        for key in redis_client.scan_iter(f"repo_stats_all:{user_id}:*"):
            redis_client.delete(key)
    except Exception as e:
        log.warning(f"Failed to invalidate Redis cache: {e}")


@router.post("/all/repos/timeframe",
             response_model=list[TimeFrameAllReposResponse])
async def get_timeframe_all_repos(
        request: TimeFrameAllRepoRequest,
        current_user=Depends(get_current_user),
):
    if current_user.id != request.user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to repo stats")

    cache_key = f"repo_stats_all_timeframe:{request.user_id}:{request.start_date}:{request.end_date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get Redis cache: {e}")

    if cached:
        data = json.loads(cached)
        return [TimeFrameAllReposResponse(**repo) for repo in data]

    async with db_manager.get_session() as session:
        stmt = select(RepoDailyStats).where(
            RepoDailyStats.user_id == request.user_id,
            RepoDailyStats.date.between(request.start_date, request.end_date))
        result = await session.execute(stmt)
        stats = result.scalars().all()

    if not stats:
        if redis_client:
            try:
                redis_client.set(cache_key, json.dumps([]), ex=REDIS_TTL)
            except Exception as e:
                log.warning(f"Failed to set Redis cache: {e}")
        return []

    response_repos = [
        TimeFrameAllReposResponse(
            user_id=request.user_id,
            repo_name=repo.repo_name,
            repo_full_name=repo.repo_full_name,
            repo_url=repo.repo_url,
            commits=repo.commits,
            lines_added=repo.lines_added,
            lines_deleted=repo.lines_deleted,
            files_changed=repo.files_changed,
            files_added=repo.files_added,
            files_deleted=repo.files_deleted,
        ) for repo in stats
    ]

    if redis_client:
        try:
            redis_client.set(cache_key,
                             json.dumps([r.dict() for r in response_repos]),
                             ex=REDIS_TTL)
        except Exception as e:
            log.warning(f"Failed to set Redis cache: {e}")

    return response_repos


@router.post("/repo/timeframe", response_model=TimeFrameRepoStatsResponse)
async def get_timeframe_repo_stats(
        request: TimeFrameRepoStatsRequest,
        current_user=Depends(get_current_user),
):
    if current_user.id != request.user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to repo stats")

    cache_key = f"repo_stats_timeframe:{request.user_id}:{request.repo_full_name}:{request.start_date}:{request.end_date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get Redis cache: {e}")

    if cached:
        data = json.loads(cached)
        return TimeFrameRepoStatsResponse(**data)

    async with db_manager.get_session() as session:
        stmt = select(RepoDailyStats).where(
            RepoDailyStats.user_id == request.user_id,
            RepoDailyStats.repo_full_name == request.repo_full_name,
            RepoDailyStats.date.between(request.start_date, request.end_date),
            RepoDailyStats.repo_url == request.repo_url)
        result = await session.execute(stmt)
        stats = result.scalars().all()

    if not stats:
        resp = TimeFrameRepoStatsResponse(
            user_id=request.user_id,
            repo_name=request.repo_full_name.split("/")[-1],
            repo_full_name=request.repo_full_name,
            repo_url=request.repo_url,
            commits=0,
            lines_added=0,
            lines_deleted=0,
            files_changed=0,
            files_added=0,
            files_deleted=0,
        )
        if redis_client:
            try:
                redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
            except Exception as e:
                log.warning(f"Failed to set Redis cache: {e}")
        return resp

    # Aggregate stats for the response
    total_commits = sum(s.commits for s in stats)
    lines_added = sum(s.lines_added for s in stats)
    lines_deleted = sum(s.lines_deleted for s in stats)
    files_changed = sum(s.files_changed for s in stats)
    files_added = sum(s.files_added for s in stats)
    files_deleted = sum(s.files_deleted for s in stats)

    resp = TimeFrameRepoStatsResponse(
        user_id=request.user_id,
        repo_name=request.repo_full_name.split("/")[-1],
        repo_full_name=request.repo_full_name,
        repo_url=request.repo_url,
        commits=total_commits,
        lines_added=lines_added,
        lines_deleted=lines_deleted,
        files_changed=files_changed,
        files_added=files_added,
        files_deleted=files_deleted,
    )

    if redis_client:
        try:
            redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
        except Exception as e:
            log.warning(f"Failed to set Redis cache: {e}")

    return resp
