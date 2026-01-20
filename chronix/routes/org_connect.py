import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.logger import log
from chronix.models.db import db_manager
from chronix.models.org import Org, OrgUser
from chronix.routes.signup_refresh import refresh_daily_stats_for_org_internal
from chronix.services.email.ops.org_email_ops import send_org_signup_email
from chronix.utils.auth import get_current_user
from chronix.utils.security import encrypt_token

router = APIRouter()

GITHUB_API_BASE = "https://api.github.com"


async def store_org_token(session: AsyncSession, user_id: str, org_name: str,
                          pat: str, repos: list[dict], user_email: str,
                          user_name: str,
                          background_tasks: BackgroundTasks) -> str:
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
        background_tasks.add_task(send_org_signup_email,
                                  user_email=user_email,
                                  user_name=user_name,
                                  org_name=org_name)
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
                      background_tasks: BackgroundTasks,
                      current_user=Depends(get_current_user)):
    org_name = payload.org_name
    pat = payload.pat

    headers = {
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
    }

    # 1) Fetch org repos
    async with httpx.AsyncClient() as client:
        org_repos_resp = await client.get(
            f"{GITHUB_API_BASE}/orgs/{org_name}/repos", headers=headers)

    if org_repos_resp.status_code != 200:
        log.error(f"Failed to fetch org repos: {org_repos_resp.text}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Invalid org name or PAT (make sure the PAT was created under "
                "the correct resource owner and has the 'repo' scope)"),
        )

    repos_json = org_repos_resp.json()
    if not repos_json:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The organization has no repositories",
        )

    # 2) Try to access a single repo to verify PAT permissions actually include repo access
    test_repo_name = repos_json[0]["name"]

    async with httpx.AsyncClient() as client:
        single_repo_resp = await client.get(
            f"{GITHUB_API_BASE}/repos/{org_name}/{test_repo_name}",
            headers=headers)

    if single_repo_resp.status_code != 200:
        log.error(
            f"PAT does not have permission to access repo "
            f"{test_repo_name} for user={current_user.id} ({current_user.name})"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=
            ("PAT is valid for the org but does not have access to at least one "
             "repository. Ask an organization admin to give you access."),
        )

    # 3) Save token and repos in DB
    async with db_manager.get_session() as session:
        repo_list = [{
            "name": r["name"],
            "full_name": r["full_name"],
            "html_url": r["html_url"],
        } for r in repos_json]

        org_id = await store_org_token(session=session,
                                       user_id=current_user.id,
                                       org_name=org_name,
                                       pat=pat,
                                       repos=repo_list,
                                       user_name=current_user.name,
                                       user_email=current_user.email,
                                       background_tasks=background_tasks)

    return {"success": True, "org_id": org_id}
