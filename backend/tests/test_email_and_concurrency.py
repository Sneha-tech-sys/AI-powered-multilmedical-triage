"""Patient emails on booking events, and slot/payments behaviour under repeated or concurrent use."""
from datetime import date, timedelta
import random
import uuid

import pytest

from app.routers import appointments as appointments_router
from app.routers import payments as payments_router
from app.services.email_service import build_ics, build_message, render_email


async def _register(client) -> dict:
    password = "StrongPassword123!"
    reg = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Email Tester",
            "email": f"mail_{uuid.uuid4().hex[:8]}@example.com",
            "phone": f"+9196{random.randint(10000000, 99999999)}",
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


async def _find_open_slot(client, min_days: int = 3) -> tuple[int, str, str]:
    doctors = (await client.get("/api/doctors?limit=10")).json()["items"]
    for doc in doctors:
        for offset in range(min_days, 14):
            d = (date.today() + timedelta(days=offset)).isoformat()
            slots = await client.get(f"/api/doctors/{doc['id']}/slots?date={d}")
            if slots.status_code == 200:
                open_slots = [s for s in slots.json() if not s["is_booked"]]
                if open_slots:
                    return doc["id"], d, open_slots[0]["start_time"]
    pytest.skip("No open slot available")


async def _book(client, headers, doctor_id, day, slot):
    return await client.post(
        "/api/appointments",
        headers=headers,
        json={
            "doctor_id": doctor_id,
            "appointment_date": day,
            "slot_time": slot,
            "reason": "Knee pain <script>alert(1)</script>",
            "patient_age": 41,
            "patient_gender": "Female",
        },
    )


@pytest.mark.asyncio
async def test_payment_sends_one_confirmation_email_with_full_details(client, monkeypatch):
    monkeypatch.setattr(payments_router.settings, "RAZORPAY_KEY_ID", "")
    monkeypatch.setattr(payments_router.settings, "RAZORPAY_KEY_SECRET", "")
    sent: list[dict] = []
    monkeypatch.setattr(payments_router, "send_appointment_email", lambda d: sent.append(d))

    headers = await _register(client)
    me = (await client.get("/api/auth/me", headers=headers)).json()
    doctor_id, day, slot = await _find_open_slot(client)
    appt = await _book(client, headers, doctor_id, day, slot)
    assert appt.status_code == 201, appt.text
    appt_id = appt.json()["id"]

    pay = await client.post("/api/payments/create", headers=headers, json={"appointment_id": appt_id})
    assert pay.status_code == 201, pay.text
    for _ in range(2):  # a retried verify must not send a second email
        ok = await client.post("/api/payments/verify", headers=headers, json={"payment_id": pay.json()["id"]})
        assert ok.status_code == 200 and ok.json()["status"] == "success"

    assert len(sent) == 1
    email = sent[0]
    assert email["kind"] == "confirmed"
    assert email["to_email"] == me["email"]
    assert email["reference"] == f"MC-{appt_id:06d}"
    assert email["amount_paid"] == pay.json()["amount"]
    assert email["video_url"]

    subject, text, html_body = render_email(email)
    assert "Appointment confirmed" in subject
    assert email["doctor_name"] in text and email["date_label"] in text and email["reference"] in text
    assert "<script>" not in html_body and "&lt;script&gt;" in html_body
    msg = build_message(email)
    assert any(part.get_content_type() == "text/calendar" for part in msg.iter_attachments())


@pytest.mark.asyncio
async def test_cancelled_slot_can_be_booked_by_someone_else(client, monkeypatch):
    sent: list[dict] = []
    monkeypatch.setattr(appointments_router, "send_appointment_email", lambda d: sent.append(d))
    first, second = await _register(client), await _register(client)
    doctor_id, day, slot = await _find_open_slot(client)

    booked = await _book(client, first, doctor_id, day, slot)
    assert booked.status_code == 201, booked.text
    assert (await _book(client, second, doctor_id, day, slot)).status_code == 409

    cancel = await client.patch(f"/api/appointments/{booked.json()['id']}/cancel", headers=first)
    assert cancel.status_code == 200, cancel.text
    assert [e["kind"] for e in sent] == ["cancelled"]

    rebooked = await _book(client, second, doctor_id, day, slot)
    assert rebooked.status_code == 201, rebooked.text


def test_calendar_invite_is_utc_and_cancel_aware():
    base = {
        "appointment_id": 7, "reference": "MC-000007", "doctor_name": "Dr. A, B", "reason": "Fever",
        "video_url": None, "location": "", "start_iso": "2026-12-20T10:00:00+05:30",
        "end_iso": "2026-12-20T10:30:00+05:30",
    }
    ics = build_ics({**base, "kind": "confirmed"})
    assert "DTSTART:20261220T043000Z" in ics and "SUMMARY:Appointment with Dr. A\\, B" in ics
    assert "METHOD:CANCEL" in build_ics({**base, "kind": "cancelled"})
