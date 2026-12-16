"""24h / 2h appointment reminders, simulated at chosen moments far in the future (no real data there)."""
from datetime import date, datetime, timedelta
import random
import uuid
from zoneinfo import ZoneInfo

import pytest

from app.database import SessionLocal
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.reminder import AppointmentReminder
from app.models.user import User
from app.services import reminder_service as rs
from app.services.sms_service import normalize_phone

IST = ZoneInfo("Asia/Kolkata")


@pytest.fixture
def outbox(monkeypatch):
    sent = {"email": [], "sms": []}

    def fake_email(d, attempts=1):
        sent["email"].append(d)
        return "sent"

    def fake_sms(phone, text):
        sent["sms"].append((phone, text))
        return "sent"

    monkeypatch.setattr(rs, "deliver_email", fake_email)
    monkeypatch.setattr(rs, "send_sms", fake_sms)
    return sent


@pytest.fixture
def make_appt():
    db = SessionLocal()
    created: list[int] = []

    def _make(start: datetime, booked_at: datetime, status="confirmed", sms=True) -> int:
        doctor = db.query(Doctor).first()
        user = User(
            full_name="Reminder Patient", email=f"rem_{uuid.uuid4().hex[:8]}@example.com",
            phone="98765 43210", password_hash="x", sms_reminders=sms,
        )
        db.add(user)
        db.flush()
        appt = Appointment(
            user_id=user.id, doctor_id=doctor.id, appointment_date=start.date(),
            slot_time=start.strftime("%H:%M"), status=status, reason="Private reason: piles",
            patient_age=50, patient_gender="Male", created_at=booked_at,
        )
        db.add(appt)
        db.commit()
        created.append(appt.id)
        return appt.id

    yield _make, db
    for appt_id in created:
        appt = db.get(Appointment, appt_id)
        if appt:
            db.delete(appt.user)
    db.commit()
    db.close()


def _far_future_start(hour: int) -> datetime:
    # A random far-future day keeps these appointments away from real ones and from each other.
    day = date(2031, 1, 1) + timedelta(days=random.randint(0, 3000))
    return datetime(day.year, day.month, day.day, hour, random.choice([0, 15, 30, 45]), tzinfo=IST)


def _tick(now: datetime):
    db = SessionLocal()
    try:
        rs.plan_reminders(db, now)
        rs.send_due_reminders(db, now)
    finally:
        db.close()


def _rows(db, appt_id):
    db.expire_all()
    return {r.kind: r for r in db.query(AppointmentReminder).filter_by(appointment_id=appt_id)}


def test_24h_and_2h_each_sent_exactly_once(outbox, make_appt):
    make, db = make_appt
    start = _far_future_start(11)
    appt_id = make(start, booked_at=start - timedelta(days=5))

    _tick(start - timedelta(hours=25))  # too early
    assert outbox["email"] == []
    for minutes in (1, 5, 30):  # several workers / ticks inside the window
        _tick(start - timedelta(hours=24) + timedelta(minutes=minutes))
    assert [e["kind"] for e in outbox["email"]] == ["reminder_24h"]

    for minutes in (1, 10):
        _tick(start - timedelta(hours=2) + timedelta(minutes=minutes))
    assert [e["kind"] for e in outbox["email"]] == ["reminder_24h", "reminder_2h"]
    assert len(outbox["sms"]) == 2
    phone, text = outbox["sms"][0]
    assert phone == "98765 43210" and "piles" not in text and "MC-" in text  # no medical detail in SMS
    assert {k: r.status for k, r in _rows(db, appt_id).items()} == {"24h": "sent", "2h": "sent"}


def test_day_before_reminder_avoids_night_hours():
    start = datetime(2031, 5, 10, 7, 30, tzinfo=IST)  # 24h before = 07:30, inside quiet hours
    assert rs.due_time("24h", start, IST) == datetime(2031, 5, 8, 20, 0, tzinfo=IST)
    late = datetime(2031, 5, 10, 22, 0, tzinfo=IST)  # 24h before = 22:00
    assert rs.due_time("24h", late, IST) == datetime(2031, 5, 9, 20, 0, tzinfo=IST)
    assert rs.due_time("2h", start, IST) == datetime(2031, 5, 10, 5, 30, tzinfo=IST)


def test_late_booking_gets_only_2h_and_last_minute_booking_gets_none(outbox, make_appt):
    make, _ = make_appt
    start = _far_future_start(15)
    make(start, booked_at=start - timedelta(hours=6))
    _tick(start - timedelta(hours=5))
    _tick(start - timedelta(hours=2) + timedelta(minutes=2))
    assert [e["kind"] for e in outbox["email"]] == ["reminder_2h"]

    outbox["email"].clear()
    start2 = _far_future_start(16)
    make(start2, booked_at=start2 - timedelta(hours=1))
    _tick(start2 - timedelta(minutes=50))
    assert outbox["email"] == []


def test_server_down_at_24h_mark_sends_only_the_2h_reminder(outbox, make_appt):
    make, _ = make_appt
    start = _far_future_start(12)
    make(start, booked_at=start - timedelta(days=3))
    _tick(start - timedelta(minutes=90))  # first run after a long outage
    assert [e["kind"] for e in outbox["email"]] == ["reminder_2h"]


def test_cancelled_after_planning_is_skipped_and_opt_out_respected(outbox, make_appt, monkeypatch):
    make, db = make_appt
    start = _far_future_start(10)
    appt_id = make(start, booked_at=start - timedelta(days=3), sms=False)
    now = start - timedelta(hours=24) + timedelta(minutes=1)

    plan_db = SessionLocal()
    rs.plan_reminders(plan_db, now)
    plan_db.close()
    appt = db.get(Appointment, appt_id)
    appt.status = "cancelled"
    db.commit()

    send_db = SessionLocal()
    rs.send_due_reminders(send_db, now)
    send_db.close()
    assert outbox["email"] == [] and _rows(db, appt_id)["24h"].status == "skipped"

    appt.status = "confirmed"
    db.commit()
    _tick(start - timedelta(hours=2) + timedelta(minutes=1))
    assert [e["kind"] for e in outbox["email"]] == ["reminder_2h"]
    assert outbox["sms"] == [] and _rows(db, appt_id)["2h"].sms_status == "opted_out"


def test_failed_delivery_is_retried_then_marked_failed(make_appt, monkeypatch):
    make, db = make_appt
    monkeypatch.setattr(rs, "deliver_email", lambda d, attempts=1: "failed")
    monkeypatch.setattr(rs, "send_sms", lambda phone, text: "failed")
    start = _far_future_start(9)
    appt_id = make(start, booked_at=start - timedelta(days=3))
    base = start - timedelta(hours=2)
    _tick(base + timedelta(minutes=1))
    _tick(base + timedelta(minutes=2))  # within the 5-minute backoff: not retried yet
    assert _rows(db, appt_id)["2h"].attempts == 1
    _tick(base + timedelta(minutes=7))
    assert _rows(db, appt_id)["2h"].status == "pending"
    _tick(base + timedelta(minutes=20))
    row = _rows(db, appt_id)["2h"]
    assert row.status == "failed" and row.attempts == 3


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("98765 43210", "+919876543210"),
        ("+91-98765-43210", "+919876543210"),
        ("09876543210", "+919876543210"),
        ("919876543210", "+919876543210"),
        ("0044 20 7946 0958", "+442079460958"),
        ("2212345678", None),  # Mumbai landline: cannot receive SMS
        ("12345", None),
    ],
)
def test_phone_normalisation(raw, expected):
    assert normalize_phone(raw) == expected
