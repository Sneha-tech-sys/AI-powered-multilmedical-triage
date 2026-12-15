"""Elder-care flows: medicines, voice vitals, Saathi agent fallback, SOS, check-in, family dashboard."""
import uuid

import pytest

from app.config import get_settings
from app.services.care_service import classify_vital, normalize_time, parse_vitals_text


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Exercise the deterministic fallbacks so CI never calls an external LLM."""
    monkeypatch.setattr(get_settings(), "LLM_API_KEY", "")


async def _patient(client) -> dict[str, str]:
    email = f"care_{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Kamla Devi",
            "email": email,
            "phone": "+919876500222",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_vital_parsing_and_classification():
    parsed = {p["kind"]: p for p in parse_vitals_text("aaj mera BP 150/95 hai aur sugar 210, oxygen 97")}
    assert parsed["bp"]["value"] == 150 and parsed["bp"]["value2"] == 95
    assert parsed["sugar"]["value"] == 210
    assert parsed["spo2"]["value"] == 97
    assert parse_vitals_text("मेरा बीपी 120/80 है")[0]["kind"] == "bp"
    assert classify_vital("bp", 150, 95) == "high"
    assert classify_vital("bp", 190, 125) == "critical"
    assert classify_vital("sugar", 60) == "low"
    assert classify_vital("spo2", 88) == "critical"
    assert normalize_time("9:30 pm") == "21:30"
    assert normalize_time("25:00") is None


@pytest.mark.asyncio
async def test_medication_schedule_and_logging(client):
    headers = await _patient(client)
    today_str = (await client.get("/api/care/medications/today", headers=headers)).json()["date"]
    resp = await client.post(
        "/api/care/medications",
        headers=headers,
        # explicit start_date: count all of today's doses regardless of what time the test runs
        json={"name": "Amlodipine", "dosage": "5 mg", "times": ["9 am", "21:00"], "start_date": today_str},
    )
    assert resp.status_code == 201, resp.text
    med = resp.json()
    assert med["times"] == ["09:00", "21:00"]

    today = (await client.get("/api/care/medications/today", headers=headers)).json()
    assert len(today["doses"]) == 2

    log = await client.post(
        f"/api/care/medications/{med['id']}/log",
        headers=headers,
        json={"date": today["date"], "time": "09:00", "status": "taken"},
    )
    assert log.status_code == 200, log.text
    statuses = {d["time"]: d["status"] for d in log.json()["doses"]}
    assert statuses["09:00"] == "taken"

    bad = await client.post(
        f"/api/care/medications/{med['id']}/log",
        headers=headers,
        json={"date": today["date"], "time": "13:00", "status": "taken"},
    )
    assert bad.status_code == 400

    overview = (await client.get("/api/care/overview", headers=headers)).json()
    assert overview["dose_counts"]["taken"] == 1


@pytest.mark.asyncio
async def test_medicine_added_late_does_not_count_earlier_doses_as_missed(client):
    headers = await _patient(client)
    await client.post("/api/care/medications", headers=headers, json={"name": "Aspirin", "times": ["00:00"]})
    overview = (await client.get("/api/care/overview", headers=headers)).json()
    # 00:00 today had already passed when it was added, and no earlier day is counted
    assert overview["dose_counts"]["missed"] == 0
    assert overview["adherence"]["total"] == 0


@pytest.mark.asyncio
async def test_voice_vitals_and_saathi_agent(client):
    headers = await _patient(client)
    parsed = await client.post(
        "/api/care/vitals/parse", headers=headers, json={"text": "BP 140 over 90 and sugar 120"}
    )
    assert parsed.status_code == 200, parsed.text
    kinds = {v["kind"]: v for v in parsed.json()["saved"]}
    assert kinds["bp"]["status"] == "high"
    assert kinds["sugar"]["status"] == "normal"

    agent = await client.post(
        "/api/care/assistant", headers=headers, json={"message": "aaj pulse 72 hai", "language": "Hinglish"}
    )
    assert agent.status_code == 200, agent.text
    data = agent.json()
    assert any(a["type"] == "vital_logged" for a in data["actions"])

    emergency = await client.post(
        "/api/care/assistant", headers=headers, json={"message": "mujhe seene me dard ho raha hai"}
    )
    assert emergency.json()["urgency"] == "high"
    assert any(a["type"] == "sos_suggested" for a in emergency.json()["actions"])

    vitals = (await client.get("/api/care/vitals", headers=headers)).json()
    assert len(vitals) == 3


@pytest.mark.asyncio
async def test_family_link_sos_and_checkin(client):
    headers = await _patient(client)
    contact = await client.post(
        "/api/care/contacts",
        headers=headers,
        json={"name": "Rahul", "relation": "Son", "phone": "+919876500333"},
    )
    assert contact.status_code == 201, contact.text
    token = contact.json()["share_token"]

    sos = await client.post(
        "/api/care/sos", headers=headers, json={"latitude": 28.61, "longitude": 77.2, "message": "Fell down"}
    )
    assert sos.status_code == 201, sos.text
    assert sos.json()["contacts_alerted"] == 1

    checkin = await client.post(
        "/api/care/checkin",
        headers=headers,
        json={"mood": 2, "message": "aaj bahut akela lag raha hai", "language": "Hinglish"},
    )
    assert checkin.status_code == 201, checkin.text
    assert "low_mood" in checkin.json()["flags"]

    family = await client.get(f"/api/family/{token}")
    assert family.status_code == 200, family.text
    fam = family.json()
    assert fam["viewer"]["name"] == "Rahul"
    assert fam["sos"][0]["status"] == "active"
    assert any(a["kind"] == "sos" for a in fam["alerts"])

    resolved = await client.post(f"/api/care/sos/{sos.json()['id']}/resolve", headers=headers)
    assert resolved.json()["status"] == "resolved"

    rotated = await client.post(f"/api/care/contacts/{contact.json()['id']}/rotate-link", headers=headers)
    assert (await client.get(f"/api/family/{token}")).status_code == 404
    assert (await client.get(f"/api/family/{rotated.json()['share_token']}")).status_code == 200

    assert (await client.get("/api/family/short")).status_code == 404


@pytest.mark.asyncio
async def test_care_endpoints_require_auth_and_isolate_users(client):
    assert (await client.get("/api/care/overview")).status_code == 401
    a = await _patient(client)
    b = await _patient(client)
    med = (
        await client.post("/api/care/medications", headers=a, json={"name": "Metformin", "times": ["08:00"]})
    ).json()
    assert (await client.delete(f"/api/care/medications/{med['id']}", headers=b)).status_code == 404
    assert (await client.post("/api/care/reminders/run")).status_code == 403
