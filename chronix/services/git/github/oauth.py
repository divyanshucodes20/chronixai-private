import requests

from chronix.config import GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET, REDIRECT_URI


def get_github_auth_url(scopes=None):
    if scopes is None:
        scopes = ["read:user", "user:email", "read:org", "repo"]
    scope_str = "+".join(scopes)
    return (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={GITHUB_CLIENT_ID}&redirect_uri={REDIRECT_URI}&scope={scope_str}"
    )


def exchange_code_for_token(code: str):
    url = "https://github.com/login/oauth/access_token"
    headers = {"Accept": "application/json"}
    data = {
        "client_id": GITHUB_CLIENT_ID,
        "client_secret": GITHUB_CLIENT_SECRET,
        "code": code,
        "redirect_uri": REDIRECT_URI,
    }
    response = requests.post(url, headers=headers, data=data)
    response.raise_for_status()
    return response.json()["access_token"]
