from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AppointmentReminder(Base):
    """One reminder (24h or 2h) for one appointment time.

    The unique key (appointment, kind, start time) is what makes reminders safe with several servers or
    workers: two schedulers can both try to create the same reminder, but only one row can exist, so the
    patient is never messaged twice. A rescheduled appointment has a new start time, so it gets fresh rows.
    """

    __tablename__ = "appointment_reminders"
    __table_args__ = (
        UniqueConstraint("appointment_id", "kind", "appointment_start", name="uq_reminder_once"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    appointment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # "24h" | "2h"
    appointment_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # pending -> sent | skipped | failed
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    email_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sms_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    appointment = relationship("Appointment")
