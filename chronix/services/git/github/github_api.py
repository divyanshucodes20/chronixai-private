from datetime import date, datetime

import requests

from chronix.config import GITHUB_API_URL
from chronix.logger import log


def get_auth_headers(token: str, is_bearer: bool = True) -> dict:
    if is_bearer:
        return {"Authorization": f"Bearer {token}"}
    else:
        return {"Authorization": f"token {token}"}


def get_user(access_token: str, is_bearer: bool = True):
    headers = get_auth_headers(access_token, is_bearer)
    response = requests.get(f"{GITHUB_API_URL}/user", headers=headers)
    return response.json()


def get_user_email(access_token: str, is_bearer: bool = True):
    headers = get_auth_headers(access_token, is_bearer)
    headers["Accept"] = "application/vnd.github+json"
    email_resp = requests.get("https://api.github.com/user/emails",
                              headers=headers)
    email_resp.raise_for_status()
    emails = email_resp.json()
    primary_email = next(
        (e["email"] for e in emails if e["primary"] and e["verified"]), None)
    return primary_email


def get_user_repos(access_token: str, is_bearer: bool = True):
    headers = get_auth_headers(access_token, is_bearer)
    response = requests.get(f"{GITHUB_API_URL}/user/repos", headers=headers)
    return response.json()


# def get_today_commits(token, full_repo_name, is_bearer=True):
#     today = datetime.utcnow().replace(
#         hour=0, minute=0, second=0, microsecond=0).isoformat() + "Z"
#     url = f"https://api.github.com/repos/{full_repo_name}/commits?since={today}"
#     headers = get_auth_headers(token, is_bearer)
#     response = requests.get(url, headers=headers)

#     if response.status_code != 200:
#         log.info(
#             f"[ERROR] Failed to fetch commits: {response.status_code} {response.text}"
#         )
#         log.info(f"URL tried: {url}")

#     response.raise_for_status()
#     return response.json()


def get_today_commits_with_diffs(token,
                                 full_repo_name,
                                 github_username: str,
                                 max_commits=None,
                                 is_bearer=True,
                                 target_date=None):
    target_date = target_date or date.today()
    since = datetime.combine(target_date,
                             datetime.min.time()).isoformat() + "Z"
    commits_url = f"https://api.github.com/repos/{full_repo_name}/commits?since={since}&author={github_username}"
    headers = get_auth_headers(token, is_bearer)

    response = requests.get(commits_url, headers=headers)
    response.raise_for_status()
    commits = response.json()

    if max_commits:
        commits = commits[:max_commits]

    detailed_commits = []

    for commit in commits:
        sha = commit["sha"]
        author = commit.get("commit", {}).get("author",
                                              {}).get("name", "Unknown")
        message = commit.get("commit", {}).get("message", "")
        timestamp = commit.get("commit", {}).get("author", {}).get("date", "")

        # Get full commit details including file diffs
        detail_url = f"https://api.github.com/repos/{full_repo_name}/commits/{sha}"
        detail_response = requests.get(detail_url, headers=headers)

        if detail_response.status_code != 200:
            log.info(f"[WARNING] Failed to fetch commit detail: {sha}")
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


def get_today_repo_stats(token,
                         full_repo_name,
                         max_commits=None,
                         is_bearer=True,
                         target_date=None):
    target_date = target_date or date.today()
    since = datetime.combine(target_date,
                             datetime.min.time()).isoformat() + "Z"
    headers = get_auth_headers(token, is_bearer)

    # Fetch commits since today
    commits_url = f"https://api.github.com/repos/{full_repo_name}/commits?since={since}"
    response = requests.get(commits_url, headers=headers)
    response.raise_for_status()
    commits = response.json()

    if max_commits:
        commits = commits[:max_commits]

    # Stats counters
    commit_count = len(commits)
    lines_added = lines_deleted = 0
    changed_files = set()
    added_files = set()
    deleted_files = set()

    for commit in commits:
        sha = commit["sha"]

        # Fetch commit detail for file diffs
        detail_url = f"https://api.github.com/repos/{full_repo_name}/commits/{sha}"
        detail_response = requests.get(detail_url, headers=headers)
        if detail_response.status_code != 200:
            log.info(f"[WARNING] Failed to fetch commit detail: {sha}")
            continue

        detail_data = detail_response.json()
        files = detail_data.get("files", [])

        for f in files:
            status = f.get("status")
            lines_added += f.get("additions", 0)
            lines_deleted += f.get("deletions", 0)

            if status == "modified":
                changed_files.add(f.get("filename"))
            elif status == "added":
                added_files.add(f.get("filename"))
            elif status == "removed":
                deleted_files.add(f.get("filename"))

    return {
        "commits": commit_count,
        "lines_added": lines_added,
        "lines_deleted": lines_deleted,
        "files_changed": len(changed_files),
        "files_added": len(added_files),
        "files_deleted": len(deleted_files),
    }
