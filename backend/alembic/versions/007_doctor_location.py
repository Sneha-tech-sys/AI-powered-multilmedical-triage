"""Doctor location for nearby search; drop elder-care tables removed from the product.

Revision ID: 007_doctor_location
Revises: 006_elder_care
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "007_doctor_location"
down_revision: Union[str, None] = "006_elder_care"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

REMOVED_TABLES = (
    "care_notifications",
    "care_checkins",
    "sos_alerts",
    "care_contacts",
    "vital_readings",
    "medication_logs",
    "medications",
)


def upgrade() -> None:
    # Only exist on databases that ran an earlier development version of 006.
    for table in REMOVED_TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")

    op.add_column("doctors", sa.Column("city", sa.String(100), nullable=True))
    op.add_column("doctors", sa.Column("address", sa.String(300), nullable=True))
    op.add_column("doctors", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("doctors", sa.Column("longitude", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("doctors", "longitude")
    op.drop_column("doctors", "latitude")
    op.drop_column("doctors", "address")
    op.drop_column("doctors", "city")
