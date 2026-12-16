"""Chat: session isolation between users/guests, and answers that fit the question asked."""
import random
import uuid

import pytest

from app.services import agent_service


def _mock_llm(monkeypatch, raw_reply: str):
    monkeypatch.setattr(agent_service, "_ask_clarification_node", lambda state: {"raw_llm_reply": raw_reply})
    monkeypatch.setattr(agent_service, "_triage_graph", agent_service._build_triage_graph())


async def _register(client) -> tuple[dict, int]:
    password = "StrongPassword123!"
    reg = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Chat Tester",
            "email": f"chat_{uuid.uuid4().hex[:8]}@example.com",
            "phone": f"+9197{random.randint(10000000, 99999999)}",
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}, reg.json()["user"]["id"]


QUESTION_REPLY = (
    "Yes, a fasting sugar of 180 mg/dL is above the normal range (70-99 mg/dL). "
    "A doctor should confirm it with an HbA1c test.\n"
    '{"intent": "health_question", "needs_clarification": false, "suggested_specialties": [], "urgency": "low"}'
)


@pytest.mark.asyncio
async def test_other_users_session_is_never_reused(client, monkeypatch):
    _mock_llm(monkeypatch, QUESTION_REPLY)
    alice, _ = await _register(client)
    bob, _ = await _register(client)

    first = await client.post("/api/chat/message", headers=alice, json={"message": "my private symptom"})
    assert first.status_code == 200, first.text
    alice_session = first.json()["session_id"]

    # Bob posts into Alice's session id: he must get a fresh session, not her history.
    hijack = await client.post(
        "/api/chat/message", headers=bob, json={"message": "hello", "session_id": alice_session}
    )
    assert hijack.status_code == 200
    assert hijack.json()["session_id"] != alice_session

    assert (await client.get(f"/api/chat/sessions/{alice_session}", headers=bob)).status_code == 404
    own = await client.get(f"/api/chat/sessions/{alice_session}", headers=alice)
    assert own.status_code == 200
    assert [m["role"] for m in own.json()["messages"]] == ["user", "assistant"]


@pytest.mark.asyncio
async def test_guest_session_needs_its_token_and_body_user_id_is_ignored(client, monkeypatch):
    _mock_llm(monkeypatch, QUESTION_REPLY)
    victim, victim_id = await _register(client)
    client.cookies.clear()  # registering set auth cookies; the next requests must be anonymous

    guest = await client.post("/api/chat/message", json={"message": "hi", "user_id": victim_id})
    assert guest.status_code == 200
    sid, token = guest.json()["session_id"], guest.json()["session_token"]

    # The forged user_id did not attach the guest's chat to the victim's account.
    victim_sessions = (await client.get("/api/chat/sessions", headers=victim)).json()
    assert sid not in [s["id"] for s in victim_sessions]

    same = await client.post("/api/chat/message", json={"message": "again", "session_id": sid, "session_token": token})
    assert same.json()["session_id"] == sid
    guessed = await client.post("/api/chat/message", json={"message": "again", "session_id": sid})
    assert guessed.json()["session_id"] != sid

    assert (await client.get(f"/api/chat/sessions/{sid}")).status_code == 404
    assert (await client.get(f"/api/chat/sessions/{sid}?token={token}")).status_code == 200


@pytest.mark.asyncio
async def test_general_question_gets_answer_without_doctor_cards(client, monkeypatch):
    _mock_llm(monkeypatch, QUESTION_REPLY)
    resp = await client.post("/api/chat/message", json={"message": "My sugar is 180 mg/dl, is that high?"})
    data = resp.json()
    # Not swallowed by the dosage filter because it mentions "mg".
    assert "180 mg/dL is above the normal range" in data["reply"]
    assert '"intent"' not in data["reply"]
    assert data["suggested_doctors"] == [] and data["suggested_specialties"] == []


@pytest.mark.asyncio
async def test_reply_without_json_block_does_not_invent_doctors(client, monkeypatch):
    _mock_llm(monkeypatch, "Go to Dashboard, then My Appointments, and press Cancel.")
    data = (await client.post("/api/chat/message", json={"message": "how do I cancel my booking for knee pain"})).json()
    assert data["reply"].startswith("Go to Dashboard")
    assert data["suggested_doctors"] == []


@pytest.mark.asyncio
async def test_symptom_reply_still_recommends_doctors(client, monkeypatch):
    _mock_llm(
        monkeypatch,
        "Burning after meals for two weeks can be due to acidity or gastritis. A gastroenterologist can check it.\n"
        '{"intent": "symptoms", "needs_clarification": false, "suggested_specialties": ["Gastroenterologist"], "urgency": "low"}',
    )
    data = (await client.post(
        "/api/chat/message", json={"message": "burning in my stomach after meals for two weeks"}
    )).json()
    assert data["suggested_specialties"] == ["Gastroenterologist"]
    assert len(data["suggested_doctors"]) >= 1


@pytest.mark.asyncio
async def test_llm_cannot_lower_urgency_and_high_urgency_always_shows_108(client, monkeypatch):
    _mock_llm(
        monkeypatch,
        "This needs to be checked today.\n"
        '{"intent": "symptoms", "needs_clarification": false, "suggested_specialties": ["Neurologist"], "urgency": "high"}',
    )
    data = (await client.post("/api/chat/message", json={"message": "sudden numbness in one arm"})).json()
    assert data["urgency"] == "high"
    assert "108" in data["reply"]


@pytest.mark.asyncio
async def test_minor_bleeding_is_answered_not_short_circuited(client, monkeypatch):
    _mock_llm(
        monkeypatch,
        "Gums that bleed when brushing are most often due to gum inflammation (gingivitis).\n"
        '{"intent": "symptoms", "needs_clarification": true, "suggested_specialties": [], "urgency": "low"}',
    )
    data = (await client.post("/api/chat/message", json={"message": "my gums are bleeding while brushing"})).json()
    assert "gingivitis" in data["reply"]
    assert data["urgency"] != "high"


def test_fallback_answers_app_questions_without_llm():
    reply = agent_service._app_help_answer("how can I cancel my appointment?", "English")
    assert reply and "Cancel" in reply
    assert agent_service._app_help_answer("I have knee pain, need an appointment", "English") is None
