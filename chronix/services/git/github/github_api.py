import requests
from datetime import datetime, timezone

from chronix.config import GITHUB_API_URL

def get_user(access_token: str):
    headers = {"Authorization": f"Bearer {access_token}"}
    response = requests.get(f"{GITHUB_API_URL}/user", headers=headers)
    return response.json()

def get_user_email(access_token: str):
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json"
    }
    email_resp = requests.get("https://api.github.com/user/emails", headers=headers)
    email_resp.raise_for_status()
    emails = email_resp.json()
    primary_email = next((e["email"] for e in emails if e["primary"] and e["verified"]), None)
    return primary_email

def get_user_repos(access_token: str):
    headers = {"Authorization": f"Bearer {access_token}"}
    response = requests.get(f"{GITHUB_API_URL}/user/repos", headers=headers)
    return response.json()

def get_today_commits(token, full_repo_name):
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0).isoformat() + "Z"
    url = f"https://api.github.com/repos/{full_repo_name}/commits?since={today}"
    headers = {"Authorization": f"token {token}"}
    response = requests.get(url, headers=headers)

    if response.status_code != 200:
        print(f"[ERROR] Failed to fetch commits: {response.status_code} {response.text}")
        print(f"URL tried: {url}")

    response.raise_for_status()
    return response.json()

def get_today_commits_with_diffs(token, full_repo_name, max_commits=None):
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0).isoformat() + "Z"
    commits_url = f"https://api.github.com/repos/{full_repo_name}/commits?since={today}"
    headers = {"Authorization": f"token {token}"}

    response = requests.get(commits_url, headers=headers)
    response.raise_for_status()
    commits = response.json()

    if max_commits:
        commits = commits[:max_commits]

    detailed_commits = []

    for commit in commits:
        sha = commit["sha"]
        author = commit.get("commit", {}).get("author", {}).get("name", "Unknown")
        message = commit.get("commit", {}).get("message", "")
        timestamp = commit.get("commit", {}).get("author", {}).get("date", "")

        # Get full commit details including file diffs
        detail_url = f"https://api.github.com/repos/{full_repo_name}/commits/{sha}"
        detail_response = requests.get(detail_url, headers=headers)

        if detail_response.status_code != 200:
            print(f"[WARNING] Failed to fetch commit detail: {sha}")
            continue

        detail_data = detail_response.json()
        files = detail_data.get("files", [])

        file_changes = []
        for f in files:
            file_changes.append({
                "filename": f.get("filename"),
                "status": f.get("status"),
                "patch": f.get("patch") or "",  # fallback to empty string
            })

        detailed_commits.append({
            "sha": sha,
            "author": author,
            "message": message,
            "timestamp": timestamp,
            "files": file_changes,
        })

    return detailed_commits

