"""Elder-care tables: medications, dose logs, vitals, records, caregivers, SOS, check-ins, notifications.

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
        "medications",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        _user_fk(),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("dosage", sa.String(100), nullable=True),
        sa.Column("instructions", sa.String(255), nullable=True),
        sa.Column("times", sa.JSON(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        _ts(),
    )
    op.create_table(
        "medication_logs",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column(
            "medication_id",
            sa.Integer(),
            sa.ForeignKey("medications.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        _user_fk(),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("scheduled_time", sa.String(5), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        _ts("logged_at"),
        sa.UniqueConstraint("medication_id", "scheduled_date", "scheduled_time", name="uq_med_log_dose"),
    )
    op.create_table(
        "vital_readings",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        _user_fk(),
        sa.Column("kind", sa.String(20), nullable=False, index=True),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("value2", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("note", sa.String(255), nullable=True),
        sa.Column("source", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("status", sa.String(20), nullable=False, server_default="normal"),
        sa.Column(
            "recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False, index=True
        ),
    )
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
    op.create_table(
        "care_contacts",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        _user_fk(),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("relation", sa.String(50), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("is_emergency", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("share_token", sa.String(64), nullable=False, unique=True, index=True),
        _ts(),
    )
    op.create_table(
        "sos_alerts",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        _user_fk(),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("trigger", sa.String(20), nullable=False, server_default="button"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        _ts(),
    )
    op.create_table(
        "care_checkins",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        _user_fk(),
        sa.Column("mood", sa.Integer(), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("ai_reply", sa.Text(), nullable=False),
        sa.Column("flags", sa.JSON(), nullable=True),
        _ts(),
    )
    op.create_table(
        "care_notifications",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        _user_fk(),
        sa.Column(
            "contact_id",
            sa.Integer(),
            sa.ForeignKey("care_contacts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False, server_default="in_app"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False, index=True
        ),
    )


def downgrade() -> None:
    for table in (
        "care_notifications",
        "care_checkins",
        "sos_alerts",
        "care_contacts",
        "health_records",
        "vital_readings",
        "medication_logs",
        "medications",
    ):
        op.drop_table(table)
