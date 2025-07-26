user_jinja = """
Summarize today's GitHub activity by repo and commits:

{% for repo, commits in commits_by_repo.items() %}
Repo: {{ repo }}
{% for commit in commits %}
- Commit Message: {{ commit.message }}
  Author: {{ commit.author }}
  Timestamp: {{ commit.timestamp }}
  {% for file in commit.files or [] %}
  File: {{ file.filename }}
  Patch:
  {{ file.patch or "[no patch]" }}
  {% endfor %}
{% endfor %}

---
{% endfor %}
"""


system_jinja = """
You are an AI developer assistant. Summarize the repo-wise work done today.
Focus on purpose and scope of each change. Be concise and informative.
"""
