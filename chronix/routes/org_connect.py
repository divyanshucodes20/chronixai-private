import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.models.db import db_manager
from chronix.models.org import Org, OrgUser
from chronix.routes.signup_refresh import refresh_daily_stats_for_org_internal
from chronix.utils.auth import get_current_user
from chronix.utils.security import encrypt_token

router = APIRouter()

GITHUB_API_BASE = "https://api.github.com"


async def store_org_token(
    session: AsyncSession,
    user_id: str,
    org_name: str,
    pat: str,
    repos: list[dict],
) -> str:
    encrypted_pat = encrypt_token(pat)
    stmt = select(Org).where(Org.name == org_name)
    result = await session.execute(stmt)
    org = result.scalar_one_or_none()
    if not org:
        org = Org(name=org_name)
        session.add(org)
        await session.commit()
        await session.refresh(org)

    stmt = select(OrgUser).where(OrgUser.user_id == user_id,
                                 OrgUser.org_id == org.id)
    res = await session.execute(stmt)
    org_user = res.scalar_one_or_none()

    if org_user:
        org_user.pat_encrypted = encrypted_pat
    else:
        org_user = OrgUser(user_id=user_id,
                           org_id=org.id,
                           org_name=org_name,
                           pat_encrypted=encrypted_pat)
        session.add(org_user)
        await refresh_daily_stats_for_org_internal(org_id=org.id,
                                                   user_id=user_id,
                                                   session=session,
                                                   org_name=org_name,
                                                   encrypted_pat=encrypted_pat,
                                                   repos=[{
                                                       "name":
                                                       r["name"],
                                                       "full_name":
                                                       r["full_name"],
                                                       "html_url":
                                                       r["html_url"]
                                                   } for r in repos])

    await session.commit()
    return org.id


class OrgConnectRequest(BaseModel):
    org_name: str
    pat: str


@router.post("/org/connect")
async def connect_org(payload: OrgConnectRequest,
                      current_user=Depends(get_current_user)):
    org_name = payload.org_name
    pat = payload.pat

    url = f"{GITHUB_API_BASE}/orgs/{org_name}/repos"
    headers = {
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json"
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, headers=headers)

    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=
            "Invalid org name or PAT (make sure resource owner is set to the organization)"
        )

    async with db_manager.get_session() as session:
        repo_list = [{
            "name": r["name"],
            "full_name": r["full_name"],
            "html_url": r["html_url"]
        } for r in response.json()
                     if "name" in r and "full_name" in r and "html_url" in r]
        org_id = await store_org_token(session=session,
                                       user_id=current_user.id,
                                       org_name=org_name,
                                       pat=pat,
                                       repos=repo_list)

    return {"success": True, "org_id": org_id}
