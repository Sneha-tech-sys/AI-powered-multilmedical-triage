from datetime import date, timedelta
import hashlib
import hmac
import random
import uuid

import pytest

from app.routers import payments as payments_router

FAKE_KEY_ID = "rzp_test_unittest"
FAKE_SECRET = "unit-test-secret"


async def _book_open_slot(client) -> tuple[dict, int]:
    email = f"pay_test_{uuid.uuid4().hex[:8]}@example.com"
    password = "StrongPassword123!"
    reg = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Payment Tester",
            "email": email,
            "phone": f"+9198{random.randint(10000000, 99999999)}",
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    doctors = (await client.get("/api/doctors?limit=10")).json()["items"]
    for doc in doctors:
        for offset in range(1, 14):
            d = (date.today() + timedelta(days=offset)).isoformat()
            slots = await client.get(f"/api/doctors/{doc['id']}/slots?date={d}")
            open_slots = [s for s in slots.json() if not s["is_booked"]] if slots.status_code == 200 else []
            if open_slots:
                book = await client.post(
                    "/api/appointments",
                    headers=headers,
                    json={
                        "doctor_id": doc["id"],
                        "appointment_date": d,
                        "slot_time": open_slots[0]["start_time"],
                        "reason": "Payment test",
                        "patient_age": 30,
                        "patient_gender": "Female",
                    },
                )
                if book.status_code == 201:
                    return headers, book.json()["id"]
    pytest.fail("No open slot available for payment test")


@pytest.mark.asyncio
async def test_razorpay_mode_requires_valid_signature(client, monkeypatch):
    monkeypatch.setattr(payments_router.settings, "RAZORPAY_KEY_ID", FAKE_KEY_ID)
    monkeypatch.setattr(payments_router.settings, "RAZORPAY_KEY_SECRET", FAKE_SECRET)

    order_id = f"order_{uuid.uuid4().hex[:14]}"

    class FakeResp:
        status_code = 200

        def json(self):
            return {"id": order_id}

    monkeypatch.setattr(payments_router.httpx, "post", lambda *a, **k: FakeResp())

    config = (await client.get("/api/payments/config")).json()
    assert config == {"mode": "razorpay", "key_id": FAKE_KEY_ID}

    headers, appt_id = await _book_open_slot(client)
    created = await client.post(
        "/api/payments/create", headers=headers, json={"appointment_id": appt_id, "payment_method": "razorpay"}
    )
    assert created.status_code == 201, created.text
    assert created.json()["razorpay_order_id"] == order_id
    payment_id = created.json()["id"]

    # Skipping Razorpay (the old sandbox shortcut) must not confirm the appointment
    skipped = await client.post("/api/payments/verify", headers=headers, json={"payment_id": payment_id})
    assert skipped.status_code == 400

    forged = await client.post(
        "/api/payments/verify",
        headers=headers,
        json={
            "payment_id": payment_id,
            "razorpay_order_id": order_id,
            "razorpay_payment_id": "pay_fake",
            "razorpay_signature": "0" * 64,
        },
    )
    assert forged.status_code == 400

    rzp_payment_id = f"pay_{uuid.uuid4().hex[:14]}"
    signature = hmac.new(FAKE_SECRET.encode(), f"{order_id}|{rzp_payment_id}".encode(), hashlib.sha256).hexdigest()
    ok = await client.post(
        "/api/payments/verify",
        headers=headers,
        json={
            "payment_id": payment_id,
            "razorpay_order_id": order_id,
            "razorpay_payment_id": rzp_payment_id,
            "razorpay_signature": signature,
        },
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "success"


@pytest.mark.asyncio
async def test_sandbox_mode_when_keys_missing(client, monkeypatch):
    monkeypatch.setattr(payments_router.settings, "RAZORPAY_KEY_ID", "")
    monkeypatch.setattr(payments_router.settings, "RAZORPAY_KEY_SECRET", "")
    assert (await client.get("/api/payments/config")).json()["mode"] == "sandbox"
