from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from google_auth_oauthlib.flow import Flow

from chronix.config import (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET,
                            GOOGLE_REDIRECT_URI, REDIRECT_URI)
from chronix.models.db import db_manager
from chronix.models.user import User
from chronix.utils.auth import get_current_user

router = APIRouter()
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


@router.get("/auth/google")
async def google_auth():
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [GOOGLE_REDIRECT_URI],
            }
        },
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI)
    auth_url, state = flow.authorization_url(access_type="offline",
                                             include_granted_scopes="true")
    response = RedirectResponse(auth_url)
    response.set_cookie("oauth_state", state, httponly=True)
    return response


@router.get("/oauth/google/callback")
async def google_callback(request: Request,
                          user: User = Depends(get_current_user)):
    state = request.cookies.get("oauth_state")
    if not state:
        raise HTTPException(status_code=400, detail="Missing OAuth state")

    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [REDIRECT_URI],
            }
        },
        scopes=SCOPES,
        state=state,
        redirect_uri=REDIRECT_URI)

    flow.fetch_token(authorization_response=str(request.url))
    creds = flow.credentials

    # Store minimal token info in DB
    async with db_manager.get_session() as session:
        db_user = await session.get(User, user.id)
        db_user.gsheet_creds = {
            "token": creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri
        }
        await session.commit()

    return {"message": "Google Sheets connected successfully!"}
