"""Locust concurrency load test: 500 users race for the exact same appointment slot."""

from datetime import date, timedelta
import socket
import uuid
import gevent
from gevent.lock import BoundedSemaphore
from locust import FastHttpUser, between, events, task
import requests

_LOCK = BoundedSemaphore(1)
_SHARED_STATE: dict = {
    "token": None,
    "doctor_id": None,
    "appointment_date": None,
    "slot_time": None,
    "counts": {"201": 0, "409": 0, "other": 0},
}


def _resolve_reachable_host(raw_host: str) -> str:
    """Resolve localhost to 127.0.0.1 if server binds IPv4 only (common on Windows)."""
    host = (raw_host or "http://127.0.0.1:8000").rstrip("/")
    if "://localhost:" in host or host.endswith("://localhost"):
        port_part = host.split("://localhost", 1)[1]
        port = int(port_part.lstrip(":")) if port_part.startswith(":") else 80
        try:
            with socket.create_connection(("::1", port), timeout=0.3):
                return host
        except OSError:
            return host.replace("://localhost", "://127.0.0.1", 1)
    return host


@events.test_start.add_listener
def on_test_start(environment, **_kwargs):
    """Register/login a load-test user and locate one unbooked slot for all 500 users."""
    host = _resolve_reachable_host(environment.host or "http://127.0.0.1:8000")
    environment.host = host
    _SHARED_STATE["counts"] = {"201": 0, "409": 0, "other": 0}

    email = f"locust_race_{uuid.uuid4().hex[:8]}@example.com"
    password = "LoadTestPassword123!"

    reg_resp = requests.post(
        f"{host}/api/auth/register",
        json={
            "full_name": "Locust Race Tester",
            "email": email,
            "phone": "+919999900001",
            "password": password,
            "confirm_password": password,
        },
        timeout=15,
    )
    if reg_resp.status_code not in (200, 201):
        raise RuntimeError(f"Failed to register Locust test user: {reg_resp.status_code} {reg_resp.text}")

    token = reg_resp.json()["access_token"]
    _SHARED_STATE["token"] = token

    doctors_resp = requests.get(f"{host}/api/doctors?limit=10", timeout=15)
    doctors = doctors_resp.json().get("items", [])
    if not doctors:
        raise RuntimeError("No doctors available in DB for load test.")

    for doc in doctors:
        for offset in range(1, 14):
            target_date = (date.today() + timedelta(days=offset)).isoformat()
            slots_resp = requests.get(
                f"{host}/api/doctors/{doc['id']}/slots?date={target_date}",
                timeout=10,
            )
            if slots_resp.status_code == 200:
                open_slots = [s for s in slots_resp.json() if not s["is_booked"]]
                if open_slots:
                    _SHARED_STATE["doctor_id"] = doc["id"]
                    _SHARED_STATE["appointment_date"] = target_date
                    _SHARED_STATE["slot_time"] = open_slots[0]["start_time"]
                    print(
                        f"[Locust Setup] Host={host} Target slot -> doctor_id={doc['id']} "
                        f"date={target_date} time={open_slots[0]['start_time']}",
                        flush=True,
                    )
                    return

    raise RuntimeError("No open appointment slots found in the next 14 days.")


@events.test_stop.add_listener
def on_test_stop(environment, **_kwargs):
    """Print exact booking race summary after load test finishes."""
    counts = _SHARED_STATE["counts"]
    print(
        f"\n[Locust Double-Booking Assertion] "
        f"201 Created={counts['201']}, 409 Conflict={counts['409']}, Other={counts['other']}",
        flush=True,
    )


class SlotRaceUser(FastHttpUser):
    """Simulates a patient attempting to book the shared target slot once."""

    wait_time = between(0.05, 0.15)
    network_timeout = 30.0
    connection_timeout = 30.0

    @task
    def attempt_shared_slot_booking(self):
        token = _SHARED_STATE["token"]
        if not token or not _SHARED_STATE["doctor_id"]:
            gevent.sleep(1)
            return

        idem_key = f"locust-{uuid.uuid4().hex}"
        with self.client.post(
            "/api/appointments",
            headers={
                "Authorization": f"Bearer {token}",
                "X-Idempotency-Key": idem_key,
            },
            json={
                "doctor_id": _SHARED_STATE["doctor_id"],
                "appointment_date": _SHARED_STATE["appointment_date"],
                "slot_time": _SHARED_STATE["slot_time"],
                "reason": "Concurrency load test booking",
                "patient_age": 32,
                "patient_gender": "Female",
            },
            name="POST /api/appointments [shared slot race]",
            catch_response=True,
        ) as response:
            with _LOCK:
                if response.status_code == 201:
                    _SHARED_STATE["counts"]["201"] += 1
                    response.success()
                elif response.status_code == 409:
                    _SHARED_STATE["counts"]["409"] += 1
                    response.success()
                else:
                    _SHARED_STATE["counts"]["other"] += 1
                    response.failure(f"Unexpected status {response.status_code}: {response.text}")

        # Park user for remainder of test window so each virtual user attempts once
        gevent.sleep(40)
