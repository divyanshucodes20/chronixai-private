from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select

from chronix.models.db import db_manager
from chronix.models.org import OrgUserDailyStats
from chronix.models.stats import UserDailyStats
from chronix.utils.auth import get_current_org_user, get_current_user

router = APIRouter()


@router.get("/org/{org_id}/summary-range")
async def get_org_summary_range(
        org_id: str,
        start_date: date_type = Query(...),
        end_date: date_type = Query(...),
        current_org_user=Depends(get_current_org_user),
):
    """
    Return org user's summaries for each date in given range.
    """
    if current_org_user.org_id != org_id:
        raise HTTPException(status_code=403, detail="Unauthorized access")

    async with db_manager.get_session() as session:
        stmt = select(OrgUserDailyStats).where(
            OrgUserDailyStats.org_id == org_id,
            OrgUserDailyStats.user_id == current_org_user.user_id,
            OrgUserDailyStats.date.between(start_date, end_date)).order_by(
                OrgUserDailyStats.date.asc())

        result = await session.execute(stmt)
        org_user_stats = result.scalars().all()

        summaries = [{
            "date": s.date,
            "summary": s.summary_text,
        } for s in org_user_stats]

        return {
            "org_id": org_id,
            "user_id": current_org_user.user_id,
            "data": summaries
        }


@router.get("/user/summary-range")
async def get_user_summary_range(
        start_date: date_type = Query(...),
        end_date: date_type = Query(...),
        current_user=Depends(get_current_user),
):
    """
    Return user's summary text for each date in the given range.
    """
    async with db_manager.get_session() as session:
        stmt = select(UserDailyStats).where(
            UserDailyStats.user_id == current_user.id,
            UserDailyStats.date.between(start_date, end_date)).order_by(
                UserDailyStats.date.asc())

        result = await session.execute(stmt)
        user_stats = result.scalars().all()

        summaries = [{
            "date": u.date,
            "summary": u.summary_text,
        } for u in user_stats]

        return {"user_id": current_user.id, "data": summaries}
