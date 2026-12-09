
"""add github token lifecycle fields

Revision ID: a0c5ad0e5ef3
Revises: 9b5c6c373008
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a0c5ad0e5ef3"
down_revision: Union[str, Sequence[str], None] = "9b5c6c373008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "github_accounts",
        sa.Column("github_user_id", sa.BigInteger(), nullable=True),
    )

    op.add_column(
        "github_accounts",
        sa.Column("refresh_token_encrypted", sa.Text(), nullable=True),
    )

    op.add_column(
        "github_accounts",
        sa.Column(
            "access_token_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "github_accounts",
        sa.Column(
            "refresh_token_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("github_accounts", "refresh_token_expires_at")
    op.drop_column("github_accounts", "access_token_expires_at")
    op.drop_column("github_accounts", "refresh_token_encrypted")
    op.drop_column("github_accounts", "github_user_id")
