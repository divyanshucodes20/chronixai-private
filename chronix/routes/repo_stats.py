from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from chronix.models.db import db_manager
from chronix.models.stats import RepoDailyStats
from chronix.utils.auth import get_current_user


class RepoStatsQuery(BaseModel):
    user_id: str
    repo_full_name: str
    date: date_type
    repo_url: str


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


router = APIRouter()


@router.get("/repo/stats", response_model=RepoStatsResponse)
async def get_repo_stats(
        repo_stats_query: RepoStatsQuery,
        current_user=Depends(get_current_user),
):
    user_id = repo_stats_query.user_id
    repo_full_name = repo_stats_query.repo_full_name
    date = repo_stats_query.date
    repo_url = repo_stats_query.repo_url
    if current_user.id != user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to repo stats")
    async with db_manager.get_session() as session:
        stmt = select(RepoDailyStats).where(
            RepoDailyStats.user_id == user_id,
            RepoDailyStats.repo_full_name == repo_full_name,
            RepoDailyStats.date == date, RepoDailyStats.repo_url == repo_url)
        result = await session.execute(stmt)
        repo_stats = result.scalar_one_or_none()

        if not repo_stats:
            return RepoStatsResponse(
                user_id=user_id,
                repo_name=repo_stats_query.repo_full_name.split("/")[-1],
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
                highlights=None
            )

        highlights = None
        if repo_stats.highlights:
            highlights = repo_stats.highlights.split(", ")

        return RepoStatsResponse(user_id=repo_stats.user_id,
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


@router.get("/all/repos", response_model=list[AllReposResponse])
async def get_top_repos(
        current_user=Depends(get_current_user),
        user_id: str = Query(...),
        date: date_type = Query(...),
):
    if not current_user.id != user_id:
        raise HTTPException(status_code=403,
                            detail="Unauthorized access to top repos")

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
        top_repos = result.scalars().all()
    
    if not top_repos:
        return AllReposResponse(
            repo_name="",
            repo_full_name="",
            repo_url="",
            commits=0,
            lines_added=0,
            lines_deleted=0,
            files_changed=0,
            files_added=0,
            files_deleted=0,
        )

    response_repos = []
    for repo in top_repos:

        response_repos.append(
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
            ))

    return response_repos
