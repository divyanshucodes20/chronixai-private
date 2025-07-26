from flask import Flask, redirect, request, session, jsonify
from chronix.services.git.github.oauth import get_github_auth_url, exchange_code_for_token
from chronix.services.git.github.github_api import get_user, get_user_repos, get_today_commits_with_diffs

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

    import asyncio
    from chronix.utils.summary import summarize_all_commits
    summary = asyncio.run(summarize_all_commits(commits_by_repo))

    # Optionally write to Excel
    from chronix.utils.misc import write_summaries_to_excel
    write_summaries_to_excel(user["login"], { "All Repos": summary })

    return jsonify({
        "user": user["login"],
        "summary": summary,
        "excel_saved": True
    })

if __name__ == "__main__":
    app.run(debug=True)
