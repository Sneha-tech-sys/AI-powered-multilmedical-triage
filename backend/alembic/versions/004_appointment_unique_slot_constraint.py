"""Add strict UNIQUE constraint on appointments (doctor_id, appointment_date, slot_time).

Revision ID: 004_appointment_unique_slot_constraint
Revises: 003_rag_and_semantic_search
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op

revision: str = "004_unique_slot_constraint"
down_revision: Union[str, None] = "003_rag_and_semantic_search"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_appointment_slot_strict",
        "appointments",
        ["doctor_id", "appointment_date", "slot_time"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_appointment_slot_strict", "appointments", type_="unique")
