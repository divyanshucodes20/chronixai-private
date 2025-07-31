"""Merge heads

Revision ID: dc21aa9eb7ea
Revises: 8b293196a0ae, fd71cab0ab4d
Create Date: 2025-07-31 00:31:34.669755

"""
from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = 'dc21aa9eb7ea'
down_revision: str | Sequence[str] | None = ('8b293196a0ae', 'fd71cab0ab4d')
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""


def downgrade() -> None:
    """Downgrade schema."""
