from datetime import date, timedelta
import uuid
import pytest


@pytest.mark.asyncio
async def test_admin_and_doctor_portal_rbac(client):
    # 1. Patient cannot access admin or doctor endpoints
    email = f"patient_rbac_{uuid.uuid4().hex[:8]}@example.com"
    reg = await client.post(
        "/api/auth/register",
        json={
            "full_name": "RBAC Patient",
            "email": email,
            "phone": "+919876500333",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    patient_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    assert (await client.get("/api/admin/stats", headers=patient_headers)).status_code == 403
    assert (await client.get("/api/doctor/appointments", headers=patient_headers)).status_code == 403

    # 2. Admin can access stats, users, and bookings
    admin_login = await client.post(
        "/api/auth/login",
        json={"email": "admin@medicare.local", "password": "Admin@123"},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    stats_resp = await client.get("/api/admin/stats", headers=admin_headers)
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert "total_users" in stats and "total_bookings" in stats and "total_revenue" in stats

    users_resp = await client.get("/api/admin/users?page=1&limit=20", headers=admin_headers)
    assert users_resp.status_code == 200 and len(users_resp.json()["items"]) >= 1

    bookings_resp = await client.get("/api/admin/bookings", headers=admin_headers)
    assert bookings_resp.status_code == 200

    # 3. Doctor portal RBAC, schedule toggle, status update, and prescription upload
    doc_login = await client.post(
        "/api/auth/login",
        json={"email": "doctor1@medicare.local", "password": "Doctor@123"},
    )
    assert doc_login.status_code == 200, doc_login.text
    doc_user = doc_login.json()["user"]
    assert doc_user["role"] == "doctor" and doc_user["doctor_id"] is not None
    doc_headers = {"Authorization": f"Bearer {doc_login.json()['access_token']}"}

    # Book an appointment for doctor1's doctor_id so doctor1 sees it
    doc_id = doc_user["doctor_id"]
    target_date = None
    target_time = None
    for offset in range(1, 14):
        d = (date.today() + timedelta(days=offset)).isoformat()
        sl = await client.get(f"/api/doctors/{doc_id}/slots?date={d}")
        open_slots = [s for s in sl.json() if not s["is_booked"]]
        if open_slots:
            target_date, target_time = d, open_slots[0]["start_time"]
            break
    assert target_date is not None

    booked = await client.post(
        "/api/appointments",
        headers=patient_headers,
        json={
            "doctor_id": doc_id,
            "appointment_date": target_date,
            "slot_time": target_time,
            "reason": "RBAC doctor portal test",
            "patient_age": 35,
            "patient_gender": "Male",
        },
    )
    assert booked.status_code == 201
    appt_id = booked.json()["id"]

    doc_appts = await client.get("/api/doctor/appointments", headers=doc_headers)
    assert doc_appts.status_code == 200
    assert any(a["id"] == appt_id for a in doc_appts.json())

    # Approve and save prescription with PDF
    upd = await client.patch(
        f"/api/doctor/appointments/{appt_id}",
        headers=doc_headers,
        json={"status": "confirmed"},
    )
    assert upd.status_code == 200 and upd.json()["status"] == "confirmed"

    rx = await client.post(
        f"/api/doctor/appointments/{appt_id}/prescription",
        headers=doc_headers,
        data={"prescription_text": "Rest and follow up in 5 days."},
        files={"file": ("rx.pdf", b"%PDF-1.4\n%test\n", "application/pdf")},
    )
    assert rx.status_code == 200
    assert rx.json()["prescription_pdf_path"].startswith("uploads/")

    sched = await client.get("/api/doctor/schedule", headers=doc_headers)
    assert sched.status_code == 200 and len(sched.json()) > 0
    slot_id = sched.json()[0]["id"]
    orig_booked = sched.json()[0]["is_booked"]
    toggled = await client.patch(f"/api/doctor/slots/{slot_id}", headers=doc_headers)
    assert toggled.status_code == 200 and toggled.json()["is_booked"] is (not orig_booked)
    # Restore original slot state
    await client.patch(f"/api/doctor/slots/{slot_id}", headers=doc_headers)
