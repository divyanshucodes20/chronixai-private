import json
from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from chronix.config import REDIS_TTL
from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.org import OrgRepoDailyStats, OrgUser
from chronix.utils.auth import get_current_org_user
from redis_client import redis_client


class OrgRepoStatsResponse(BaseModel):
    org_id: str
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


class OrgAllReposResponse(BaseModel):
    repo_name: str
    repo_full_name: str
    repo_url: str
    commits: int
    lines_added: int
    lines_deleted: int
    files_changed: int
    files_added: int
    files_deleted: int


class OrgRepoTimeFrameStatsResponse(BaseModel):
    org_id: str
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


class OrgRepoTimeFrameStatsRequest(BaseModel):
    org_id: str
    user_id: str
    repo_full_name: str
    repo_url: str
    start_date: date_type
    end_date: date_type


router = APIRouter()


@router.get("/org/{org_id}/repo/stats", response_model=OrgRepoStatsResponse)
async def get_org_repo_stats(
        org_id: str,
        repo_full_name: str = Query(...),
        date: date_type = Query(...),
        repo_url: str = Query(...),
        current_org_user: OrgUser = Depends(get_current_org_user),
):
    # Authorize
    if current_org_user.org_id != org_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to org repo stats")
    user_id = current_org_user.user_id

    cache_key = f"org_repo_stats:{org_id}:{user_id}:{repo_full_name}:{date}"
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
            if cached:
                return OrgRepoStatsResponse(**json.loads(cached))
        except Exception as e:
            log.warning(f"Failed to get Redis cache: {e}")

    async with db_manager.get_session() as session:
        stmt = select(OrgRepoDailyStats).where(
            OrgRepoDailyStats.org_id == org_id,
            OrgRepoDailyStats.user_id == user_id,
            OrgRepoDailyStats.repo_full_name == repo_full_name,
            OrgRepoDailyStats.date == date,
            OrgRepoDailyStats.repo_url == repo_url)
        result = await session.execute(stmt)
        repo_stats = result.scalar_one_or_none()

        if not repo_stats:
            resp = OrgRepoStatsResponse(
                org_id=org_id,
                user_id=user_id,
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
                redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
            return resp

        highlights = repo_stats.highlights.split(
            ", ") if repo_stats.highlights else None
        resp = OrgRepoStatsResponse(org_id=org_id,
                                    user_id=repo_stats.user_id,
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
            redis_client.set(cache_key, resp.json(), ex=REDIS_TTL)
        return resp


@router.post("/org/{org_id}/all/repos",
             response_model=list[OrgAllReposResponse])
async def get_org_top_repos(
        org_id: str,
        date: date_type = Query(...),
        current_org_user: OrgUser = Depends(get_current_org_user),
):
    user_id = current_org_user.user_id
    if current_org_user.org_id != org_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to org repo stats")

    cache_key = f"org_repo_stats_all:{org_id}:{user_id}:{date}"
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                return [OrgAllReposResponse(**repo) for repo in data]
        except Exception as e:
            log.warning(f"Failed to get from Redis: {e}")

    async with db_manager.get_session() as session:
        activity_score = (OrgRepoDailyStats.commits +
                          OrgRepoDailyStats.lines_added +
                          OrgRepoDailyStats.lines_deleted +
                          OrgRepoDailyStats.files_changed +
                          OrgRepoDailyStats.files_added +
                          OrgRepoDailyStats.files_deleted)
        stmt = select(OrgRepoDailyStats).where(
            OrgRepoDailyStats.org_id == org_id,
            OrgRepoDailyStats.user_id == user_id,
            OrgRepoDailyStats.date == date).order_by(
                activity_score.desc()).with_only_columns(
                    OrgRepoDailyStats.repo_name,
                    OrgRepoDailyStats.repo_full_name,
                    OrgRepoDailyStats.repo_url,
                    OrgRepoDailyStats.commits,
                    OrgRepoDailyStats.lines_added,
                    OrgRepoDailyStats.lines_deleted,
                    OrgRepoDailyStats.files_changed,
                    OrgRepoDailyStats.files_added,
                    OrgRepoDailyStats.files_deleted,
                )
        result = await session.execute(stmt)
        top_repos = result.all()

    if not top_repos:
        if redis_client:
            redis_client.set(cache_key, json.dumps([]), ex=REDIS_TTL)
        return []

    response_repos = [
        OrgAllReposResponse(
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
        redis_client.set(cache_key,
                         json.dumps([r.dict() for r in response_repos]),
                         ex=REDIS_TTL)
    return response_repos


@router.post("/org/repo/timeframe",
             response_model=OrgRepoTimeFrameStatsResponse)
async def get_org_repo_timeframe_stats(
    request: OrgRepoTimeFrameStatsRequest,
    current_org_user=Depends(get_current_org_user)):
    if current_org_user.org_id != request.org_id or current_org_user.user_id != request.user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to org repo stats")
    cache_key = f"org_repo_timeframe_stats:{request.org_id}:{request.user_id}:{request.repo_full_name}:{request.start_date}:{request.end_date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get from Redis: {e}")
    if cached:
        data = json.loads(cached)
        return OrgRepoTimeFrameStatsResponse(**data)
    async with db_manager.get_session() as session:
        stmt = select(OrgRepoDailyStats).where(
            OrgRepoDailyStats.org_id == request.org_id,
            OrgRepoDailyStats.user_id == request.user_id,
            OrgRepoDailyStats.repo_full_name == request.repo_full_name,
            OrgRepoDailyStats.repo_url == request.repo_url,
            OrgRepoDailyStats.date.between(request.start_date,
                                           request.end_date))
        result = await session.execute(stmt)
        stats = result.scalars().all()
    if not stats:
        resp = OrgRepoTimeFrameStatsResponse(
            org_id=request.org_id,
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
    total_commits = sum(getattr(s, 'commits', 0) for s in stats)
    lines_added = sum(getattr(s, 'lines_added', 0) for s in stats)
    lines_deleted = sum(getattr(s, 'lines_deleted', 0) for s in stats)
    files_changed = sum(getattr(s, 'files_changed', 0) for s in stats)
    files_added = sum(getattr(s, 'files_added', 0) for s in stats)
    files_deleted = sum(getattr(s, 'files_deleted', 0) for s in stats)
    resp = OrgRepoTimeFrameStatsResponse(
        org_id=request.org_id,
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


class OrgAllReposTimeFrameRequest(BaseModel):
    org_id: str
    user_id: str
    start_date: date_type
    end_date: date_type


class OrgAllReposTimeFrameResponse(BaseModel):
    org_id: str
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


@router.post("/org/all/repos/timeframe",
             response_model=list[OrgAllReposTimeFrameResponse])
async def get_org_all_repos_timeframe(
        request: OrgAllReposTimeFrameRequest,
        current_org_user=Depends(get_current_org_user),
):
    if current_org_user.org_id != request.org_id or current_org_user.user_id != request.user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to org repo stats")
    cache_key = f"org_all_repos_timeframe:{request.org_id}:{request.user_id}:{request.start_date}:{request.end_date}"
    cached = None
    if redis_client:
        try:
            cached = redis_client.get(cache_key)
        except Exception as e:
            log.warning(f"Failed to get from Redis: {e}")
    if cached:
        data = json.loads(cached)
        return [OrgAllReposTimeFrameResponse(**repo) for repo in data]
    async with db_manager.get_session() as session:
        stmt = select(OrgRepoDailyStats).where(
            OrgRepoDailyStats.org_id == request.org_id,
            OrgRepoDailyStats.user_id == request.user_id,
            OrgRepoDailyStats.date.between(request.start_date,
                                           request.end_date))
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
        OrgAllReposTimeFrameResponse(
            org_id=request.org_id,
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
