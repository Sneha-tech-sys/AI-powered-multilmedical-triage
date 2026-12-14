from datetime import date, timedelta
import uuid
import pytest


@pytest.mark.asyncio
async def test_booking_slot_lock_conflict_and_idempotency(client):
    email = f"book_test_{uuid.uuid4().hex[:8]}@example.com"
    password = "StrongPassword123!"
    reg_resp = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Booking Tester",
            "email": email,
            "phone": "+919876500222",
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg_resp.status_code == 201
    token = reg_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    doctors_resp = await client.get("/api/doctors?limit=10")
    assert doctors_resp.status_code == 200
    doctors = doctors_resp.json()["items"]
    assert len(doctors) >= 1

    target_doc_id = None
    target_date = None
    target_time = None
    for doc in doctors:
        for offset in range(1, 14):
            d = (date.today() + timedelta(days=offset)).isoformat()
            slots_resp = await client.get(f"/api/doctors/{doc['id']}/slots?date={d}")
            if slots_resp.status_code == 200:
                open_slots = [s for s in slots_resp.json() if not s["is_booked"]]
                if open_slots:
                    target_doc_id = doc["id"]
                    target_date = d
                    target_time = open_slots[0]["start_time"]
                    break
        if target_doc_id is not None:
            break

    assert target_doc_id is not None, "Expected at least one open slot"

    idem_key = f"pytest-idem-{uuid.uuid4().hex}"
    payload = {
        "doctor_id": target_doc_id,
        "appointment_date": target_date,
        "slot_time": target_time,
        "reason": "Pytest booking flow check",
        "patient_age": 31,
        "patient_gender": "Female",
    }

    # First booking succeeds with 201
    book_1 = await client.post(
        "/api/appointments",
        headers={**headers, "X-Idempotency-Key": idem_key},
        json=payload,
    )
    assert book_1.status_code == 201, book_1.text
    appt_id = book_1.json()["id"]

    # Replay with same X-Idempotency-Key returns cached 201 with same id
    book_replay = await client.post(
        "/api/appointments",
        headers={**headers, "X-Idempotency-Key": idem_key},
        json=payload,
    )
    assert book_replay.status_code == 201
    assert book_replay.json()["id"] == appt_id

    # Verify slot is now marked booked
    slots_after = await client.get(f"/api/doctors/{target_doc_id}/slots?date={target_date}")
    matching = [s for s in slots_after.json() if s["start_time"] == target_time]
    assert matching and matching[0]["is_booked"] is True

    # Re-booking same slot without idempotency key returns 409 Conflict
    book_conflict = await client.post(
        "/api/appointments",
        headers=headers,
        json=payload,
    )
    assert book_conflict.status_code == 409
