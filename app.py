from flask import Flask, redirect, request, session, jsonify
from chronix.services.git.github.oauth import get_github_auth_url, exchange_code_for_token
from chronix.services.git.github.github_api import get_user, get_user_repos, get_today_commits_with_diffs,get_user_email

app = Flask(__name__)
app.secret_key = "supersecret"  # Replace in production

@app.route("/")
def home():
    if "access_token" in session:
        return redirect("/profile")
    return '<a href="/login">Login with GitHub</a>'

@app.route("/login")
def login():
    return redirect(get_github_auth_url())

@app.route("/callback")
def callback():
    code = request.args.get("code")
    access_token = exchange_code_for_token(code)
    session["access_token"] = access_token
    return redirect("/profile")

@app.route("/profile")
def profile():
    access_token = session.get("access_token")
    if not access_token:
        return redirect("/login")

    user = get_user(access_token)
    repos = get_user_repos(access_token)

    commits_by_repo = {}

    # Step 1: collect commits across all repos
    for repo in repos:
        try:
            commits = get_today_commits_with_diffs(access_token, repo["full_name"])
            commits_by_repo[repo["full_name"]] = commits
        except Exception as e:
            print(f"Skipping {repo['full_name']} due to error: {e}")
            commits_by_repo[repo["full_name"]] = []

    # import asyncio
    # from chronix.utils.summary import summarize_all_commits
    # summary = asyncio.run(summarize_all_commits(commits_by_repo))

    # # Optionally write to Excel
    # from chronix.utils.misc import write_summaries_to_excel
    # write_summaries_to_excel(user["login"], { "All Repos": summary })

    return jsonify({
        "user": user,
        "email": get_user_email(access_token),
        # "repos": repos,
        # "commits_by_repo": commits_by_repo,
        # "summary": summary,
        # "excel_saved": True,  # Assuming Excel writing is successful
    })

if __name__ == "__main__":
    app.run(debug=True)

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
