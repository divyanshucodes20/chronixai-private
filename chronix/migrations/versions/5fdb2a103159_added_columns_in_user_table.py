"""Added columns in user table

Revision ID: 5fdb2a103159
Revises: 411863e8bb16
Create Date: 2025-08-14 20:02:39.961348
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '5fdb2a103159'
down_revision: str | Sequence[str] | None = '411863e8bb16'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create the enum type first
    exportformat_enum = sa.Enum('EXCEL', 'NOTION', 'BOTH', name='exportformat')
    exportformat_enum.create(op.get_bind(), checkfirst=True)

    # Add columns
    op.add_column(
        'users',
        sa.Column('export_summary_to', exportformat_enum, nullable=True))
    op.add_column('users', sa.Column('gsheet_id', sa.String(), nullable=True))
    op.add_column(
        'users',
        sa.Column('gsheet_creds',
                  postgresql.JSON(astext_type=sa.Text()),
                  nullable=True))
    op.add_column('users', sa.Column('notion_db_id',
                                     sa.String(),
                                     nullable=True))
    op.add_column(
        'users',
        sa.Column('notion_creds',
                  postgresql.JSON(astext_type=sa.Text()),
                  nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # Drop columns first
    op.drop_column('users', 'notion_creds')
    op.drop_column('users', 'notion_db_id')
    op.drop_column('users', 'gsheet_creds')
    op.drop_column('users', 'gsheet_id')
    op.drop_column('users', 'export_summary_to')

    # Drop enum type
    exportformat_enum = sa.Enum('EXCEL', 'NOTION', 'BOTH', name='exportformat')
    exportformat_enum.drop(op.get_bind(), checkfirst=True)
