"""Appointment reminders 24 hours and 2 hours before a confirmed visit, by email and SMS.

Rules that matter in practice:
- Only confirmed (paid) appointments are reminded, and the status is checked again just before sending,
  so a patient who cancelled or was rescheduled never gets a stale reminder.
- No reminder for something the patient booked after that reminder was due: someone who books 5 hours
  ahead has just had a confirmation email and gets only the 2-hour reminder.
- The day-before reminder is not sent at night; it moves to the evening before.
- If the server was down when a reminder was due, it is sent on restart while still useful; if the
  2-hour reminder is already due, the day-before one is skipped rather than sending two at once.
- Safe with several workers or servers: each reminder is a database row with a unique key, claimed
  with SELECT ... FOR UPDATE SKIP LOCKED, so it is sent once.
- SMS never contains the reason for visit or the specialty (lock screens, shared family phones).

Runs as a background thread in the API (REMINDERS_ENABLED) or once per call from cron:
    python -m app.services.reminder_service
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import threading
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import SessionLocal
from app.models.appointment import Appointment
from app.models.reminder import AppointmentReminder
from app.services.email_service import booking_reference, build_appointment_email, deliver_email
from app.services.sms_service import send_sms

logger = logging.getLogger(__name__)

# kind -> (how long before the visit, stop trying once the visit is closer than this)
REMINDER_RULES: dict[str, tuple[timedelta, timedelta]] = {
    "24h": (timedelta(hours=24), timedelta(hours=3)),
    "2h": (timedelta(hours=2), timedelta(minutes=20)),
}
MAX_ATTEMPTS = 3
RETRY_BACKOFF = timedelta(minutes=5)
BATCH_SIZE = 100


def appointment_start(appt: Appointment, tz: ZoneInfo) -> datetime:
    hour, minute = (int(p) for p in appt.slot_time.split(":")[:2])
    d = appt.appointment_date
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=tz)


def due_time(kind: str, start: datetime, tz: ZoneInfo) -> datetime:
    """When a reminder should go out, keeping the day-before one out of night hours (local time)."""
    settings = get_settings()
    due = (start - REMINDER_RULES[kind][0]).astimezone(tz)
    if kind == "24h":
        evening = settings.REMINDER_QUIET_START_HOUR - 1
        if due.hour >= settings.REMINDER_QUIET_START_HOUR:
            due = due.replace(hour=evening, minute=0, second=0, microsecond=0)
        elif due.hour < settings.REMINDER_QUIET_END_HOUR:
            due = (due - timedelta(days=1)).replace(hour=evening, minute=0, second=0, microsecond=0)
    return due


def plan_reminders(db: Session, now: datetime) -> int:
    """Create a row for every reminder that is due now. Idempotent: existing rows are left alone."""
    tz = ZoneInfo(get_settings().CLINIC_TIMEZONE)
    today = now.astimezone(tz).date()
    appointments = (
        db.query(Appointment)
        .filter(
            Appointment.status == "confirmed",
            Appointment.appointment_date >= today,
            Appointment.appointment_date <= today + timedelta(days=2),
        )
        .all()
    )
    created = 0
    for appt in appointments:
        start = appointment_start(appt, tz)
        for kind, (_, stop_before) in REMINDER_RULES.items():
            due = due_time(kind, start, tz)
            if now < due or now >= start - stop_before:
                continue
            if appt.created_at and appt.created_at > due:
                continue  # booked after this reminder was due; the confirmation email covers it
            if kind == "24h" and now >= due_time("2h", start, tz):
                continue  # the 2-hour reminder is due as well; send that one only
            result = db.execute(
                pg_insert(AppointmentReminder)
                .values(appointment_id=appt.id, kind=kind, appointment_start=start, due_at=due,
                        status="pending", attempts=0)
                .on_conflict_do_nothing(constraint="uq_reminder_once")
                .returning(AppointmentReminder.id)
            )
            created += len(result.fetchall())  # rowcount is unreliable for ON CONFLICT DO NOTHING
    db.commit()
    return created


def _sms_text(kind: str, d: dict[str, Any]) -> str:
    time_label = d["time_label"].split(" – ")[0]
    ref = d["reference"]
    if kind == "2h":
        where = f"Video: {d['video_url']}" if d.get("video_url") else "Please arrive 10 min early."
        return f"MediCare AI: Your appointment with {d['doctor_name']} is today at {time_label} ({ref}). {where}"
    day = datetime.fromisoformat(d["start_iso"]).strftime("%a %d %b")
    return (
        f"MediCare AI: Reminder - appointment with {d['doctor_name']} on {day}, {time_label} ({ref}). "
        f"Can't come? Reschedule or cancel: {d['dashboard_url']}"
    )


def _send_one(db: Session, row: AppointmentReminder, now: datetime) -> None:
    tz = ZoneInfo(get_settings().CLINIC_TIMEZONE)
    appt = (
        db.query(Appointment)
        .options(joinedload(Appointment.user), joinedload(Appointment.doctor), joinedload(Appointment.payments))
        .filter(Appointment.id == row.appointment_id)
        .first()
    )
    # Re-check at send time: cancelled, rescheduled or already past means this reminder is stale.
    if (
        not appt
        or appt.status != "confirmed"
        or appointment_start(appt, tz) != row.appointment_start.astimezone(tz)
        or now >= row.appointment_start
    ):
        row.status = "skipped"
        return

    row.attempts += 1
    data = build_appointment_email(db, appt, f"reminder_{row.kind}")  # type: ignore[arg-type]
    if row.email_status not in ("sent", "logged"):
        row.email_status = deliver_email(data, attempts=1) if data else "no_email"
    user = appt.user
    if row.sms_status not in ("sent", "logged", "invalid_number", "opted_out"):
        if not user or not user.sms_reminders:
            row.sms_status = "opted_out"
        elif data:
            row.sms_status = send_sms(user.phone, _sms_text(row.kind, data))

    delivered = {row.email_status, row.sms_status} & {"sent", "logged"}
    if delivered:
        row.status = "sent"
        row.sent_at = now
        row.last_error = None
    elif row.attempts >= MAX_ATTEMPTS or row.email_status == "rejected":
        row.status = "failed"
        row.last_error = f"email={row.email_status} sms={row.sms_status}"
        logger.error("Reminder %s for %s failed: %s", row.kind, booking_reference(row.appointment_id), row.last_error)
    else:
        # Stays pending, but not due again straight away: an outage of the mail/SMS provider usually
        # lasts minutes, so retrying in the same run would just burn all attempts at once.
        row.last_error = f"email={row.email_status} sms={row.sms_status}"
        row.due_at = now + RETRY_BACKOFF * row.attempts


def send_due_reminders(db: Session, now: datetime, limit: int = BATCH_SIZE) -> int:
    """Send pending reminders one at a time. Each row is locked only while it is being sent."""
    processed = 0
    while processed < limit:
        row = (
            db.query(AppointmentReminder)
            .filter(AppointmentReminder.status == "pending", AppointmentReminder.due_at <= now)
            .order_by(AppointmentReminder.due_at)
            .with_for_update(skip_locked=True)
            .first()
        )
        if row is None:
            break
        try:
            _send_one(db, row, now)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Reminder %s crashed; will retry", row.id)
            # Count the attempt so a reminder that always crashes cannot block the queue forever.
            failed = db.get(AppointmentReminder, row.id)
            if failed:
                failed.attempts += 1
                if failed.attempts >= MAX_ATTEMPTS:
                    failed.status = "failed"
                db.commit()
            break
        processed += 1
    return processed


def run_once(now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        planned = plan_reminders(db, now)
        sent = send_due_reminders(db, now)
        return {"planned": planned, "processed": sent}
    finally:
        db.close()


# ---------------------------------------------------------------- background worker

_stop = threading.Event()
_thread: threading.Thread | None = None


def _loop() -> None:
    interval = max(15, get_settings().REMINDER_POLL_SECONDS)
    while not _stop.is_set():
        try:
            result = run_once()
            if result["planned"] or result["processed"]:
                logger.info("Reminders: %s", result)
        except Exception:
            logger.exception("Reminder run failed")
        _stop.wait(interval)


def start_reminder_worker() -> None:
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="appointment-reminders", daemon=True)
    _thread.start()


def stop_reminder_worker() -> None:
    _stop.set()
    if _thread:
        _thread.join(timeout=5)


if __name__ == "__main__":  # for an external cron, e.g. every 5 minutes
    logging.basicConfig(level=logging.INFO)
    print(run_once())
