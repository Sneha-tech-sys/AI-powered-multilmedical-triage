"""Add user role, doctor_id FK, and appointment prescription fields for RBAC portals.

Revision ID: 005_roles_and_doctor_portal
Revises: 004_unique_slot_constraint
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "005_roles_and_doctor_portal"
down_revision: Union[str, None] = "004_unique_slot_constraint"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=20), server_default="patient", nullable=False),
    )
    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('patient','doctor','admin')",
    )
    op.add_column("users", sa.Column("doctor_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_users_doctor_id",
        "users",
        "doctors",
        ["doctor_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column("appointments", sa.Column("prescription_text", sa.Text(), nullable=True))
    op.add_column(
        "appointments",
        sa.Column("prescription_pdf_path", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("appointments", "prescription_pdf_path")
    op.drop_column("appointments", "prescription_text")
    op.drop_constraint("fk_users_doctor_id", "users", type_="foreignkey")
    op.drop_column("users", "doctor_id")
    op.drop_constraint("ck_users_role", "users", type_="check")
    op.drop_column("users", "role")
