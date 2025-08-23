from datetime import date, datetime

import httpx

from chronix.logger import log

GITHUB_API_URL = "https://api.github.com"


def get_auth_headers(token: str, is_bearer: bool = True) -> dict:
    if is_bearer:
        return {"Authorization": f"Bearer {token}"}
    else:
        return {"Authorization": f"token {token}"}


async def get_org_repos(token: str, org_name: str) -> list[dict]:
    """
    Fetch all repositories for an organization using the provided token.
    Returns a list of dicts with 'name', 'full_name', 'html_url'.
    """
    headers = get_auth_headers(token, is_bearer=True)
    url = f"{GITHUB_API_URL}/orgs/{org_name}/repos?per_page=100"
    async with httpx.AsyncClient() as client:
        response = await client.get(url, headers=headers)

    if response.status_code != 200:
        log.info(
            f"[ERROR] Failed to fetch org repos: {response.status_code} {response.text}"
        )
        response.raise_for_status()

    repos_data = response.json()
    return [{
        "name": r["name"],
        "full_name": r["full_name"],
        "html_url": r["html_url"]
    } for r in repos_data]


async def get_today_org_commits(token: str,
                                full_repo_name: str,
                                github_username: str,
                                target_date=None) -> list[dict]:
    """
    Fetch all commits for the org repo made today by the given GitHub username.
    """
    target_date = target_date or date.today()
    since = datetime.combine(target_date,
                             datetime.min.time()).isoformat() + "Z"
    url = f"{GITHUB_API_URL}/repos/{full_repo_name}/commits?since={since}&author={github_username}"
    headers = get_auth_headers(token, is_bearer=True)

    async with httpx.AsyncClient() as client:
        response = await client.get(url, headers=headers)

    if response.status_code != 200:
        log.info(
            f"[ERROR] Failed to fetch commits: {response.status_code} {response.text}"
        )
        response.raise_for_status()

    return response.json()


async def get_today_org_commits_with_diffs(
        token: str,
        full_repo_name: str,
        github_username: str,
        target_date=None,  #target date can be None
        max_commits: int | None = None) -> list[dict]:
    """
    Fetch today's commits by user with full diff info for a repo in the org.
    """
    commits = await get_today_org_commits(token,
                                          full_repo_name,
                                          github_username,
                                          target_date=target_date)
    if max_commits:
        commits = commits[:max_commits]

    detailed_commits = []
    headers = get_auth_headers(token, is_bearer=True)

    async with httpx.AsyncClient() as client:
        for commit in commits:
            sha = commit["sha"]
            author = commit.get("commit", {}).get("author",
                                                  {}).get("name", "Unknown")
            message = commit.get("commit", {}).get("message", "")
            timestamp = commit.get("commit", {}).get("author",
                                                     {}).get("date", "")

            detail_url = f"{GITHUB_API_URL}/repos/{full_repo_name}/commits/{sha}"
            detail_response = await client.get(detail_url, headers=headers)
            if detail_response.status_code != 200:
                log.info(f"[WARNING] Failed to fetch commit detail: {sha}")
                continue

            detail_data = detail_response.json()
            files = detail_data.get("files", [])

            file_changes = [{
                "filename": f.get("filename"),
                "status": f.get("status"),
                "patch": f.get("patch") or ""
            } for f in files]

            detailed_commits.append({
                "sha": sha,
                "author": author,
                "message": message,
                "timestamp": timestamp,
                "files": file_changes,
            })

    return detailed_commits


async def get_today_org_repo_stats(token: str,
                                   full_repo_name: str,
                                   github_username: str,
                                   max_commits: int | None = None) -> dict:
    """
    Fetch summary stats for the org repo for commits by the given GitHub username today.
    """
    commits = await get_today_org_commits(token, full_repo_name,
                                          github_username)
    if max_commits:
        commits = commits[:max_commits]

    commit_count = len(commits)
    lines_added = lines_deleted = 0
    files_changed = files_added = files_deleted = 0
    headers = get_auth_headers(token, is_bearer=True)

    async with httpx.AsyncClient() as client:
        for commit in commits:
            sha = commit["sha"]
            detail_url = f"{GITHUB_API_URL}/repos/{full_repo_name}/commits/{sha}"
            detail_response = await client.get(detail_url, headers=headers)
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
                    files_changed += 1
                elif status == "added":
                    files_added += 1
                elif status == "removed":
                    files_deleted += 1

    return {
        "commits": commit_count,
        "lines_added": lines_added,
        "lines_deleted": lines_deleted,
        "files_changed": files_changed,
        "files_added": files_added,
        "files_deleted": files_deleted,
    }
