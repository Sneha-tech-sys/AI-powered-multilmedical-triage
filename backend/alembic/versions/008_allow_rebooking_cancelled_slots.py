"""Let a cancelled slot be booked again.

004 added a UNIQUE (doctor_id, appointment_date, slot_time) constraint that also counts cancelled
appointments, so once anyone cancelled, that slot returned 409 to every later patient. The partial
unique index from 001 (WHERE status != 'cancelled') already guarantees one active booking per slot.

Revision ID: 008_rebook_cancelled_slots
Revises: 007_doctor_location
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from alembic import op

revision: str = "008_rebook_cancelled_slots"
down_revision: Union[str, None] = "007_doctor_location"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE appointments DROP CONSTRAINT IF EXISTS uq_appointment_slot_strict")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_appointment_doctor_date_slot "
        "ON appointments (doctor_id, appointment_date, slot_time) WHERE status != 'cancelled'"
    )


def downgrade() -> None:
    op.create_unique_constraint(
        "uq_appointment_slot_strict",
        "appointments",
        ["doctor_id", "appointment_date", "slot_time"],
    )
