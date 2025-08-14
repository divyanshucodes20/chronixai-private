from fastapi import APIRouter, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse

from chronix.models.db import db_manager
from chronix.models.user import User
from chronix.utils.auth import get_current_user

router = APIRouter()


@router.get("/auth/notion")
async def notion_auth():
    """
    Notion uses integration tokens, so we can redirect user to a page explaining
    how to get the token and database ID. For simplicity, you can show a form
    to submit token and database ID.
    """
    # Example redirect to instructions page
    return RedirectResponse(
        url=
        "https://www.notion.so/my-integrations"  # guide users to create integration
    )


@router.post("/oauth/notion/callback")
async def notion_callback(integration_token: str = Form(...),
                          database_id: str = Form(...),
                          user: User = Depends(get_current_user)):
    """
    Store Notion integration token and database ID in user table
    """
    if not integration_token or not database_id:
        raise HTTPException(status_code=400,
                            detail="Missing token or database ID")

    async with db_manager.get_session() as session:
        db_user = await session.get(User, user.id)
        db_user.notion_creds = {"integration_token": integration_token}
        db_user.notion_db_id = database_id
        await session.commit()

    return {"message": "Notion connected successfully!"}
