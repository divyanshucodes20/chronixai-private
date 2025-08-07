import os
from datetime import datetime

from cryptography.fernet import Fernet
from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.config import ENCRYPTION_KEY, CRON_JOB_TRIGGER_PASSWORD
from chronix.logger import log
from chronix.models.user import AuthMode, User
from chronix.routes.signup_refresh import refresh_daily_stats_for_user
from chronix.services.notification import create_notification_service


def write_summaries_to_excel(username: str, summaries: dict):
    today_str = datetime.now().strftime("%Y-%m-%d")
    filename = f"chronix_summaries_{username}.xlsx"

    # If the file exists, load it, else create new
    if os.path.exists(filename):
        wb = load_workbook(filename)
    else:
        wb = Workbook()
        wb.remove(wb.active)  # remove default sheet

    # Add new sheet for today
    if today_str in wb.sheetnames:
        sheet = wb[today_str]
    else:
        sheet = wb.create_sheet(title=today_str)

    # Write headers
    sheet.append(["Repository", "Summary"])

    for repo, summary in summaries.items():
        sheet.append([repo, summary])

    wb.save(filename)
    print(f"[✓] Summaries saved to {filename}")


f = Fernet(ENCRYPTION_KEY)


def encrypt_token(token: str) -> str:
    return f.encrypt(token.encode()).decode()


def decrypt_token(token: str) -> str:
    return f.decrypt(token.encode()).decode()


async def store_token(session: AsyncSession,
                      github_id: int,
                      username: str,
                      email: str,
                      token: str,
                      name: str = "",
                      avatar_url: str = "",
                      followers: int = 0,
                      auth_mode: str = "OAUTH",
                      no_of_repos: int = 0) -> str:
    # return user_id if exists, else create new user then return user_id
    encrypted_token = encrypt_token(token)

    stmt = select(User).where(User.github_id == github_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if user:
        # Update
        if auth_mode == "OAUTH":
            user.access_token = encrypted_token
            user.auth_mode = AuthMode.OAUTH
        elif auth_mode == "PAT":
            user.pat_encrypted = encrypted_token
            user.auth_mode = AuthMode.PAT
        user.username = username
        user.email = email
        user.name = name
        user.avatar_url = avatar_url
        user.followers = followers
        user.no_of_repos = no_of_repos
    else:
        # Insert
        user = User(
            github_id=github_id,
            username=username,
            email=email,
            auth_mode=AuthMode[auth_mode],
            access_token=encrypted_token if auth_mode == "OAUTH" else None,
            pat_encrypted=encrypted_token if auth_mode == "PAT" else None,
            name=name,
            avatar_url=avatar_url,
            followers=followers,
            no_of_repos=no_of_repos)
        session.add(user)
        await refresh_daily_stats_for_user(user, session)
        notification_srv = create_notification_service()
        msg = f"New user {username} created with ID {user.id} and GitHub ID {github_id}. auth_mode: {auth_mode}"
        log.info(msg)
        await notification_srv.emit(msg)

    await session.commit()
    return user.id

def verify_pass_of_cron(password: str) -> bool:
    return password == CRON_JOB_TRIGGER_PASSWORD