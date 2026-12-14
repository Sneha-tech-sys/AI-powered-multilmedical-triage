"""Widen doctors.photo_url from String(500) to Text for SVG data URIs.

Revision ID: 002_widen_doctor_photo_url
Revises: 001_initial_schema
Create Date: 2026-12-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "002_widen_doctor_photo_url"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "doctors",
        "photo_url",
        existing_type=sa.String(length=500),
        type_=sa.Text(),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "doctors",
        "photo_url",
        existing_type=sa.Text(),
        type_=sa.String(length=500),
        existing_nullable=False,
    )
