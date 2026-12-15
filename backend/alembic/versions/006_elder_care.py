"""Health records table for uploaded medical reports (revision id kept for existing databases).

Revision ID: 006_elder_care
Revises: 005_roles_and_doctor_portal
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "006_elder_care"
down_revision: Union[str, None] = "005_roles_and_doctor_portal"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ts(name: str = "created_at") -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _user_fk() -> sa.Column:
    return sa.Column(
        "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )


def upgrade() -> None:
    op.create_table(
        "health_records",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        _user_fk(),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("record_type", sa.String(30), nullable=False, server_default="report"),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("ai_data", sa.JSON(), nullable=True),
        _ts(),
    )


def downgrade() -> None:
    op.drop_table("health_records")
