from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from chronix.services.git.github.oauth import get_github_auth_url, exchange_code_for_token
from chronix.services.git.github.github_api import get_user, get_user_repos, get_today_commits_with_diffs, get_user_email

router = APIRouter()

@router.get("/login")
def login_redirect():
    return RedirectResponse(url=get_github_auth_url())

# @router.post("/pat-login")
# def login_with_pat(request: PATLoginRequest):
#     token = request.pat_token
#     user = get_user(token)
#     if not user.get("id"):
#         raise HTTPException(401, "Invalid PAT")
#     store_token(user["id"], token, method="PAT")  # Store securely
#     return {"message": "Authenticated via PAT", "user": user}

# @router.get("/callback")
# def oauth_callback(request: Request):
#     code = request.query_params.get("code")
#     token = exchange_code_for_token(code)
#     user = get_user(token)
#     store_token(user["id"], token, method="OAUTH")
#     return RedirectResponse("/dashboard")
