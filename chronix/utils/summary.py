import os

from jinja2 import Template
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chronix.config import DEFAULT_LLM_SRV, GEMINI_MODEL, LOW_TOKEN_THRESHOLD
from chronix.models.usage import LLMSystemUsage
from chronix.services.llm.llm_service import create_llm_service
from chronix.services.notification import create_notification_service

PROMPT_DIR = os.path.join(os.path.dirname(__file__), "../prompts/summary")


def read_prompt(name: str) -> str:
    with open(os.path.join(PROMPT_DIR, name), encoding="utf-8") as f:
        return f.read()


async def summarize_all_commits_repo_wise(commits_by_repo: dict[str,
                                                                list[dict]],
                                          user_id: str, user_name: str,
                                          session: AsyncSession) -> str:
    if not any(commits_by_repo.values()):
        return "No commits found today."

    filtered_commits_by_repo = {
        repo: commits
        for repo, commits in commits_by_repo.items() if commits
    }

    # Read Jinja templates from file
    user_template = Template(read_prompt("user.jinja"))
    system_template = Template(read_prompt("system.jinja"))

    # Render the prompts
    user_prompt = user_template.render(
        commits_by_repo=filtered_commits_by_repo)
    system_prompt = system_template.render()

    # Ask the LLM
    llm = await create_llm_service()
    summary, usages = await llm.ask(system_prompt, user_prompt)
    tokens_used = await update_system_token_usage(
        llm_model=GEMINI_MODEL,
        total_token_used=usages.total_token,
        session=session)
    notification_srv = create_notification_service()
    remaining_tokens = usages.max_tokens - tokens_used
    if remaining_tokens < LOW_TOKEN_THRESHOLD:
        await notification_srv.emit_error(
            f"Low token warning: Remaining tokens are {remaining_tokens}.")
    await notification_srv.emit_usages(
        user_id=user_id,
        user_name=user_name,
        usages=usages,
        remaining_tokens=remaining_tokens,
        purpose="Summarize all commits repo-wise")
    return summary


import json


def parse_llm_summary_response(
    llm_response: str
) -> tuple[str, dict[str, str], list[dict], dict[str, str], str]:
    parsed = json.loads(llm_response)
    user_summary = parsed.get("user_summary", "")
    repo_summary = parsed.get("repo_summary", {})
    suggestions = parsed.get("suggestions", [])
    highlights = parsed.get("highlights", {})
    tomorrow_suggestions = parsed.get("tomorrow_suggestions",
                                      "")  # This should be a string
    return user_summary, repo_summary, suggestions, highlights, tomorrow_suggestions


async def update_system_token_usage(llm_model: str, total_token_used: int,
                                    session: AsyncSession) -> int:
    result = await session.execute(
        select(LLMSystemUsage).where(LLMSystemUsage.llm_model == llm_model))
    row = result.scalar_one_or_none()

    if not row:
        row = LLMSystemUsage(
            llm_model=llm_model,
            llm_srv=DEFAULT_LLM_SRV,
            total_token_used=total_token_used,
        )
        session.add(row)
    else:
        row.total_token_used += total_token_used

    await session.commit()
    return row.total_token_used
