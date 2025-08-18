def aggregate_user_stats_from_repos(repo_stats) -> dict:
    total_commits = sum(r.commits for r in repo_stats)
    total_lines_added = sum(r.lines_added for r in repo_stats)
    total_lines_deleted = sum(r.lines_deleted for r in repo_stats)
    total_files_changed = sum(r.files_changed for r in repo_stats)
    total_files_added = sum(r.files_added for r in repo_stats)
    total_files_deleted = sum(r.files_deleted for r in repo_stats)

    return {
        "commits": total_commits,
        "lines_added": total_lines_added,
        "lines_deleted": total_lines_deleted,
        "files_changed": total_files_changed,
        "files_added": total_files_added,
        "files_deleted": total_files_deleted,
    }
