import asyncio
from jinja2 import Template
from chronix.services.llm.llm_service import create_llm_service
from chronix.prompts.commit_summary import user_jinja, system_jinja

import asyncio
from jinja2 import Template
from chronix.services.llm.llm_service import create_llm_service
from chronix.prompts.commit_summary import user_jinja, system_jinja

async def summarize_all_commits(commits_by_repo: dict[str, list[dict]]) -> str:
    if not any(commits_by_repo.values()):
        return "No commits found today."
    filtered_commits_by_repo = {
    repo: commits for repo, commits in commits_by_repo.items() if commits
}

    # Build the prompt using Jinja
    user_prompt = Template(user_jinja).render(commits_by_repo=filtered_commits_by_repo)
    system_prompt = Template(system_jinja).render()

    llm = await create_llm_service()
    summary, _ = await llm.ask(system_prompt, user_prompt)
    return summary

