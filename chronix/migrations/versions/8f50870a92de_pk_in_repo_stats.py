"""PK in repo_stats

Revision ID: 8f50870a92de
Revises: 3a36b6780871
Create Date: 2025-08-23 13:52:46.824164

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '8f50870a92de'
down_revision: str | Sequence[str] | None = '3a36b6780871'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Create PK if it doesn't exist already
    op.create_primary_key("repo_daily_stats_pkey", "repo_daily_stats",
                          ["user_id", "repo_full_name", "date"])

    # Drop redundant unique constraint on org_repo_daily_stats
    op.drop_constraint("org_repo_daily_stats_uc",
                       "org_repo_daily_stats",
                       type_="unique")

    # Ensure users.email is unique
    op.create_unique_constraint("users_email_key", "users", ["email"])


def downgrade() -> None:
    # Drop users.email unique constraint
    op.drop_constraint("users_email_key", "users", type_="unique")

    # Restore unique constraint on org_repo_daily_stats
    op.create_unique_constraint(
        "org_repo_daily_stats_uc", "org_repo_daily_stats",
        ["org_id", "user_id", "repo_full_name", "date"])

    # Drop the PK we created
    op.drop_constraint("repo_daily_stats_pkey",
                       "repo_daily_stats",
                       type_="primary")
