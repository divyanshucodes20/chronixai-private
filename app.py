from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from chronix.services.git.github.oauth import get_github_auth_url, exchange_code_for_token
from chronix.services.git.github.github_api import get_user, get_user_repos, get_today_commits_with_diffs, get_user_email

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key="supersecret")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home(request: Request):
    if request.session.get("access_token"):
        return RedirectResponse(url="/profile")
    return RedirectResponse(url="/login")


@app.get("/login")
def login():
    return RedirectResponse(url=get_github_auth_url())


@app.get("/callback")
def callback(request: Request):
    code = request.query_params.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Missing code in callback")
    access_token = exchange_code_for_token(code)
    request.session["access_token"] = access_token
    return RedirectResponse(url="/profile")


@app.get("/profile")
def profile(request: Request):
    access_token = request.session.get("access_token")
    if not access_token:
        return RedirectResponse(url="/login")

    user = get_user(access_token)
    repos = get_user_repos(access_token)

    commits_by_repo = {}

    for repo in repos:
        try:
            commits = get_today_commits_with_diffs(access_token, repo["full_name"])
            commits_by_repo[repo["full_name"]] = commits
        except Exception as e:
            print(f"Skipping {repo['full_name']} due to error: {e}")
            commits_by_repo[repo["full_name"]] = []

    return JSONResponse({
        "user": user,
        "email": get_user_email(access_token),
        # "commits_by_repo": commits_by_repo,  # Uncomment if needed
    })

#sample output
# {
#   "email": "amrendrsingh960@gmail.com",
#   "user": {
#     "avatar_url": "https://avatars.githubusercontent.com/u/155738552?v=4",
#     "bio": null,
#     "blog": "https://divyanshu-portfolio-20.vercel.app",
#     "collaborators": 2,
#     "company": null,
#     "created_at": "2024-01-05T12:22:27Z",
#     "disk_usage": 111075,
#     "email": null,
#     "events_url": "https://api.github.com/users/divyanshucodes20/events{/privacy}",
#     "followers": 1,
#     "followers_url": "https://api.github.com/users/divyanshucodes20/followers",
#     "following": 0,
#     "following_url": "https://api.github.com/users/divyanshucodes20/following{/other_user}",
#     "gists_url": "https://api.github.com/users/divyanshucodes20/gists{/gist_id}",
#     "gravatar_id": "",
#     "hireable": null,
#     "html_url": "https://github.com/divyanshucodes20",
#     "id": 155738552,
#     "location": null,
#     "login": "divyanshucodes20",
#     "name": "Divyanshu Patel",
#     "node_id": "U_kgDOCUhhuA",
#     "notification_email": null,
#     "organizations_url": "https://api.github.com/users/divyanshucodes20/orgs",
#     "owned_private_repos": 16,
#     "plan": {
#       "collaborators": 0,
#       "name": "pro",
#       "private_repos": 9999,
#       "space": 976562499
#     },
#     "private_gists": 0,
#     "public_gists": 0,
#     "public_repos": 43,
#     "received_events_url": "https://api.github.com/users/divyanshucodes20/received_events",
#     "repos_url": "https://api.github.com/users/divyanshucodes20/repos",
#     "site_admin": false,
#     "starred_url": "https://api.github.com/users/divyanshucodes20/starred{/owner}{/repo}",
#     "subscriptions_url": "https://api.github.com/users/divyanshucodes20/subscriptions",
#     "total_private_repos": 16,
#     "twitter_username": null,
#     "two_factor_authentication": true,
#     "type": "User",
#     "updated_at": "2025-07-17T10:28:20Z",
#     "url": "https://api.github.com/users/divyanshucodes20",
#     "user_view_type": "private"
#   }
# }
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=5000, reload=True)