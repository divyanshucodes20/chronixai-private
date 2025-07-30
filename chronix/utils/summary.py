from jinja2 import Template

from chronix.prompts.commit_summary import system_jinja, user_jinja
from chronix.services.llm.llm_service import create_llm_service
from chronix.services.notification import create_notification_service


async def summarize_all_commits_repo_wise(
        commits_by_repo: dict[str, list[dict]]) -> str:
    if not any(commits_by_repo.values()):
        return "No commits found today."
    filtered_commits_by_repo = {
        repo: commits
        for repo, commits in commits_by_repo.items() if commits
    }

    # Build the prompt using Jinja
    user_prompt = Template(user_jinja).render(
        commits_by_repo=filtered_commits_by_repo)
    system_prompt = Template(system_jinja).render()

    llm = await create_llm_service()
    summary, _ = await llm.ask(system_prompt, user_prompt)
    return summary


import json


async def parse_llm_summary_response(
        llm_response: str, user_id: str,
        user_name: str) -> tuple[str, dict[str, str], list[dict]]:
    try:
        parsed = json.loads(llm_response)
        user_summary = parsed.get("user_summary", "")
        repo_summary = parsed.get("repo_summary", {})
        suggestions = parsed.get("suggestions", [])
        return user_summary, repo_summary, suggestions
    except json.JSONDecodeError as e:
        notification_srv = create_notification_service()
        await notification_srv.emit_error(
            f"Malformed LLM response for user {user_id}: {user_name} {llm_response}")
        raise ValueError(f"Malformed LLM response: {e}")
