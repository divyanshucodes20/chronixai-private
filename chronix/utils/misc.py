import os
from datetime import datetime
from openpyxl import Workbook, load_workbook
from cryptography.fernet import Fernet
from chronix.config import ENCRYPTION_KEY
from chronix.models.user import User, AuthMode
from sqlalchemy.ext.asyncio import AsyncSession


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

async def store_token(
    session: AsyncSession,
    user_id: str,
    username: str,
    email: str,
    token: str,
    name: str = "",
    avatar_url: str = "",
    followers: int = 0,
    auth_mode: str = "OAUTH",
):
    encrypted_token = encrypt_token(token)

    stmt = await session.get(User, str(user_id))
    if stmt:
        # Update
        if auth_mode == "OAUTH":
            stmt.access_token = encrypted_token
            stmt.auth_mode = AuthMode.OAUTH
        elif auth_mode == "PAT":
            stmt.pat_encrypted = encrypted_token
            stmt.auth_mode = AuthMode.PAT
        stmt.username = username
        stmt.email = email
        stmt.name = name
        stmt.avatar_url = avatar_url
        stmt.followers = followers
    else:
        # Insert
        stmt = User(
            id=str(user_id),
            username=username,
            email=email,
            auth_mode=AuthMode[auth_mode],
            access_token=encrypted_token if auth_mode == "OAUTH" else None,
            pat_encrypted=encrypted_token if auth_mode == "PAT" else None,
            name=name,
            avatar_url=avatar_url,
            followers=followers,
        )
        session.add(stmt)

    await session.commit()