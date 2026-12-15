"""'Saathi' — the elder-care voice assistant agent.

A tool-calling LLM agent scoped to ONE authenticated patient: it can read today's medicines, mark doses
taken, log vitals spoken aloud, list appointments, find doctors and open slots, book an appointment after
explicit confirmation, notify family, and raise an SOS. Without an LLM key a deterministic intent router
handles the most common requests so voice flows still work.
"""
from contextvars import ContextVar
from datetime import date
import json
import logging
import re
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.care import SOSAlert
from app.models.user import User
from app.services.agent_service import check_doctor_availability, search_doctors
from app.services.care_service import (
    VITAL_LABELS,
    create_vital,
    doses_for_day,
    format_vital,
    latest_vitals,
    local_now,
    log_dose,
    parse_vitals_text,
    upcoming_appointments,
)
from app.services.llm_service import detect_message_language
from app.services.notification_service import notify_contacts
from app.services.safety_service import emergency_check, injection_check

logger = logging.getLogger(__name__)

_ctx: ContextVar[dict[str, Any] | None] = ContextVar("care_agent_ctx", default=None)


def _state() -> tuple[Session, User, list[dict[str, Any]]]:
    ctx = _ctx.get()
    if ctx is None:
        raise RuntimeError("Care agent context not set")
    return ctx["db"], ctx["user"], ctx["actions"]


# ------------------------------------------------------------------ tools


@tool
def get_today_medicines() -> list[dict[str, Any]]:
    """List today's scheduled medicine doses for the patient with status (taken/missed/due/upcoming/skipped)."""
    db, user, _ = _state()
    return doses_for_day(db, user.id)


@tool
def mark_medicine_taken(medicine_name: str = "") -> dict[str, Any]:
    """Mark the patient's currently due dose(s) as taken. Pass the medicine name if the patient said one, else ''."""
    db, user, actions = _state()
    return _mark_taken(db, user, actions, medicine_name)


@tool
def log_vital_reading(kind: str, value: float, value2: float | None = None) -> dict[str, Any]:
    """Save a vital reading. kind is one of: bp, sugar, pulse, spo2, weight, temperature.
    For bp pass systolic as value and diastolic as value2."""
    db, user, actions = _state()
    kind = (kind or "").strip().lower()
    if kind not in VITAL_LABELS:
        return {"error": f"Unknown vital kind '{kind}'"}
    reading = create_vital(db, user.id, kind, float(value), value2, source="voice")
    result = {
        "kind": kind,
        "display": format_vital(kind, reading.value, reading.value2, reading.unit),
        "status": reading.status,
    }
    actions.append({"type": "vital_logged", **result})
    if reading.status == "critical":
        notify_contacts(
            db,
            user.id,
            "abnormal_vital",
            f"MediCare AI: {user.full_name} ka {VITAL_LABELS[kind]} {result['display']} record hua hai — "
            "ye critical range me hai. Kripya unse turant sampark karein.",
            emergency_only=True,
        )
        actions.append({"type": "family_notified", "reason": "critical_vital"})
    return result


@tool
def get_my_recent_vitals() -> list[dict[str, Any]]:
    """Return the patient's latest reading for each vital sign."""
    db, user, _ = _state()
    return latest_vitals(db, user.id)


@tool
def get_my_appointments() -> list[dict[str, Any]]:
    """Return the patient's upcoming doctor appointments (with video consultation links)."""
    db, user, _ = _state()
    return upcoming_appointments(db, user.id)


@tool
def book_doctor_appointment(doctor_id: int, date_str: str, slot_time: str, reason: str) -> dict[str, Any]:
    """Book an appointment ONLY after the patient has explicitly confirmed doctor, date (YYYY-MM-DD)
    and slot start time (HH:MM) in this conversation."""
    from fastapi import HTTPException

    from app.services.booking_service import book_slot

    _, user, actions = _state()
    try:
        appt = book_slot(
            db=None,
            user_id=user.id,
            doctor_id=int(doctor_id),
            appointment_date=date.fromisoformat(date_str.strip()),
            slot_time=slot_time.strip()[:5],
            reason=(reason or "Consultation via Saathi voice assistant")[:255],
            patient_age=user.age or 60,
            patient_gender=user.gender or "Other",
        )
    except HTTPException as exc:
        return {"error": exc.detail}
    except ValueError:
        return {"error": "Invalid date; use YYYY-MM-DD"}
    actions.append(
        {
            "type": "appointment_booked",
            "appointment_id": appt["id"],
            "doctor": (appt.get("doctor") or {}).get("name"),
            "date": appt["appointment_date"],
            "time": appt["slot_time"],
            "payment_url": f"/payment/{appt['id']}",
        }
    )
    return {"booked": True, "appointment_id": appt["id"], "status": appt["status"], "fee": appt["fee"]}


@tool
def notify_my_family(message: str) -> dict[str, Any]:
    """Send a message from the patient to their saved family caregivers."""
    db, user, actions = _state()
    notes = notify_contacts(db, user.id, "patient_message", f"{user.full_name} (MediCare AI): {message[:500]}")
    actions.append({"type": "family_notified", "reason": "patient_message"})
    return {"notified": sum(1 for n in notes if n.contact_id), "has_contacts": any(n.contact_id for n in notes)}


@tool
def raise_sos(reason: str) -> dict[str, Any]:
    """Raise an emergency SOS to family caregivers. Use ONLY when the patient asks for urgent help."""
    db, user, actions = _state()
    alert = _create_sos(db, user, reason, trigger="voice")
    actions.append({"type": "sos_raised", "sos_id": alert.id})
    return {"sos_id": alert.id, "family_alerted": True, "advice": "Call 108 / 112 now."}


CARE_TOOLS = [
    get_today_medicines,
    mark_medicine_taken,
    log_vital_reading,
    get_my_recent_vitals,
    get_my_appointments,
    search_doctors,
    check_doctor_availability,
    book_doctor_appointment,
    notify_my_family,
    raise_sos,
]
CARE_TOOLS_BY_NAME = {t.name: t for t in CARE_TOOLS}


# --------------------------------------------------------------- helpers


def _create_sos(
    db: Session,
    user: User,
    reason: str,
    trigger: str = "button",
    latitude: float | None = None,
    longitude: float | None = None,
) -> SOSAlert:
    alert = SOSAlert(
        user_id=user.id,
        latitude=latitude,
        longitude=longitude,
        message=(reason or "")[:1000] or None,
        trigger=trigger,
        status="active",
    )
    db.add(alert)
    db.flush()
    location = (
        f" Location: https://maps.google.com/?q={latitude},{longitude}"
        if latitude is not None and longitude is not None
        else ""
    )
    phone = f" Phone: {user.phone}." if user.phone else ""
    notify_contacts(
        db,
        user.id,
        "sos",
        f"🚨 SOS from {user.full_name} via MediCare AI. {reason or 'Needs urgent help.'}{phone}{location} "
        "Please call them now; dial 108 if they need an ambulance.",
        emergency_only=True,
    )
    return alert


def _mark_taken(db: Session, user: User, actions: list[dict[str, Any]], medicine_name: str = "") -> dict[str, Any]:
    doses = doses_for_day(db, user.id)
    name = (medicine_name or "").strip().lower()
    candidates = [d for d in doses if d["status"] == "due"]
    if not candidates:
        now_hm = local_now().strftime("%H:%M")
        past = [d for d in doses if d["status"] == "missed" and d["time"] <= now_hm]
        candidates = past[-1:] if past else []
    if name:
        named = [
            d
            for d in doses
            if d["status"] in ("due", "missed", "upcoming")
            and (name in d["name"].lower() or d["name"].lower() in name)
        ]
        candidates = named[:1] if named else candidates
    if not candidates:
        return {"marked": [], "note": "No due dose found right now."}
    marked = []
    for d in candidates:
        log_dose(db, user.id, d["medication_id"], date.fromisoformat(d["date"]), d["time"], "taken")
        marked.append({"name": d["name"], "time": d["time"]})
    actions.append({"type": "dose_logged", "doses": marked})
    return {"marked": marked}


def _reply_lang(language: str, text: str) -> str:
    if language in ("English", "Hindi", "Hinglish"):
        return language
    detected = detect_message_language(text, preferred_language="Auto")
    return detected if detected in ("Hindi", "Hinglish") else "English"


def _t(lang: str, en: str, hi: str, hing: str) -> str:
    return {"Hindi": hi, "Hinglish": hing}.get(lang, en)


def _system_prompt(user: User, lang: str) -> str:
    now = local_now()
    lang_rule = {
        "Hindi": "Reply ONLY in simple Hindi (Devanagari).",
        "Hinglish": "Reply ONLY in simple Hinglish (Hindi in Latin letters).",
        "English": "Reply in simple English, unless the user clearly writes in another language — then match it.",
    }[lang]
    return (
        f"You are 'Saathi', a patient, warm voice assistant for elderly patients at MediCare AI hospital. "
        f"You are talking to {user.full_name} (age {user.age or 'unknown'}). Today is {now.strftime('%A %Y-%m-%d')}, "
        f"time {now.strftime('%H:%M')} (India). {lang_rule}\n"
        "Your replies are read aloud: keep them to 1-3 short sentences, no markdown, no lists, no emojis, "
        "speak numbers simply. Address the person respectfully with 'ji'.\n"
        "Use tools to act on the patient's own data: today's medicines, marking a dose taken, logging vitals "
        "they speak (BP, sugar, pulse, oxygen, weight, temperature), appointments, finding doctors and open slots.\n"
        "BOOKING RULE: before calling book_doctor_appointment, tell them the doctor name, date, time and fee and ask "
        "'Shall I book it?'. Only book after they clearly say yes.\n"
        "SAFETY: never diagnose, never suggest medicines or doses. For symptoms, ask one gentle question and suggest the "
        "right type of doctor. If they describe an emergency (chest pain, can't breathe, fall with injury, unconscious, "
        "stroke signs) tell them to call 108 immediately and use raise_sos.\n"
        "If they seem lonely, be kind, chat briefly and suggest calling family."
    )


def _fallback(db: Session, user: User, actions: list[dict[str, Any]], text: str, lang: str) -> str:
    """Deterministic intent router used when the LLM is unavailable."""
    low = text.lower()
    name = (user.full_name or "").split(" ")[0]

    vitals = parse_vitals_text(text)
    if vitals:
        parts = []
        for v in vitals:
            res = log_vital_reading.invoke({"kind": v["kind"], "value": v["value"], "value2": v["value2"]})
            parts.append(f"{VITAL_LABELS[v['kind']]} {res['display']} ({res['status']})")
        joined = ", ".join(parts)
        return _t(
            lang,
            f"Saved, {name}: {joined}. Please consult a doctor if anything feels wrong.",
            f"{name} जी, मैंने सेव कर लिया: {joined}। कुछ ठीक न लगे तो डॉक्टर से ज़रूर मिलें।",
            f"{name} ji, maine save kar liya: {joined}. Kuch theek na lage to doctor se zaroor milein.",
        )

    if re.search(r"(le li|le liya|kha li|kha liya|took|taken|ले ली|खा ली|ले लिया)", low):
        res = _mark_taken(db, user, actions, "")
        if res["marked"]:
            meds = ", ".join(m["name"] for m in res["marked"])
            return _t(
                lang,
                f"Wonderful, {name}! I've marked {meds} as taken.",
                f"बहुत अच्छा {name} जी! मैंने {meds} को ली हुई मार्क कर दिया।",
                f"Bahut accha {name} ji! Maine {meds} ko le li mark kar diya.",
            )
        return _t(
            lang,
            "There's no medicine due right now. Well done for keeping track!",
            "अभी कोई दवाई बाकी नहीं है। ध्यान रखने के लिए शाबाश!",
            "Abhi koi dawai baaki nahi hai. Dhyan rakhne ke liye shabaash!",
        )

    if re.search(r"(dawai|dawa|medicine|tablet|goli|दवा|दवाई|गोली)", low):
        doses = doses_for_day(db, user.id)
        pending = [d for d in doses if d["status"] in ("due", "upcoming", "missed")]
        if not doses:
            return _t(
                lang,
                "You have no medicines scheduled yet. You can add them on the My Care page.",
                "अभी कोई दवाई शेड्यूल नहीं है। आप 'मेरी देखभाल' पेज पर जोड़ सकते हैं।",
                "Abhi koi dawai schedule nahi hai. Aap My Care page par add kar sakte hain.",
            )
        listing = ", ".join(f"{d['name']} at {d['time']}" for d in pending[:4]) or "none"
        return _t(
            lang,
            f"Today's remaining medicines: {listing}.",
            f"आज की बाकी दवाइयाँ: {listing}।",
            f"Aaj ki baaki dawaiyan: {listing}.",
        )

    if re.search(r"(appointment|doctor ke paas|kab hai|अपॉइंटमेंट)", low):
        appts = upcoming_appointments(db, user.id)
        if not appts:
            actions.append({"type": "navigate", "to": "/doctors"})
            return _t(
                lang,
                "You have no upcoming appointments. I've opened the doctors list for you.",
                "आपका कोई आने वाला अपॉइंटमेंट नहीं है। मैंने डॉक्टरों की सूची खोल दी है।",
                "Aapka koi upcoming appointment nahi hai. Maine doctors ki list khol di hai.",
            )
        a = appts[0]
        return _t(
            lang,
            f"Your next appointment is with {a['doctor_name']} on {a['date']} at {a['time']}.",
            f"आपका अगला अपॉइंटमेंट {a['doctor_name']} के साथ {a['date']} को {a['time']} बजे है।",
            f"Aapka agla appointment {a['doctor_name']} ke saath {a['date']} ko {a['time']} baje hai.",
        )

    if re.search(r"(family|parivaar|beta|beti|bete|son|daughter|बेटा|बेटी|परिवार).*(bata|batao|inform|tell|message|बता)", low):
        notify_my_family.invoke({"message": text})
        return _t(
            lang,
            "I've sent your message to your family.",
            "मैंने आपका संदेश परिवार को भेज दिया है।",
            "Maine aapka message parivaar ko bhej diya hai.",
        )

    return _t(
        lang,
        f"I'm here for you, {name}. You can tell me your BP or sugar, say 'I took my medicine', ask about appointments, or describe how you feel.",
        f"{name} जी, मैं आपके साथ हूँ। आप अपना BP या शुगर बता सकते हैं, 'दवाई ले ली' बोल सकते हैं, या अपॉइंटमेंट के बारे में पूछ सकते हैं।",
        f"{name} ji, main aapke saath hoon. Aap apna BP ya sugar bata sakte hain, 'dawai le li' bol sakte hain, ya appointment ke baare me pooch sakte hain.",
    )


def run_care_agent(
    db: Session,
    user: User,
    message: str,
    history: list[dict[str, str]] | None = None,
    language: str = "Auto",
) -> dict[str, Any]:
    """Run one Saathi turn; returns reply text, UI actions, language and urgency."""
    text = (message or "").strip()
    lang = _reply_lang(language, text)
    actions: list[dict[str, Any]] = []
    token = _ctx.set({"db": db, "user": user, "actions": actions})
    try:
        is_injection, rejection = injection_check(text)
        if is_injection:
            return {"reply": rejection, "actions": [], "language": lang, "urgency": "low"}

        is_emergency, urgency = emergency_check(text)
        if is_emergency:
            actions.append({"type": "sos_suggested"})
            reply = _t(
                lang,
                "This may be an emergency. Please call 108 right now. Tap the red SOS button and I will alert your family.",
                "यह इमरजेंसी हो सकती है। कृपया अभी 108 पर कॉल करें। लाल SOS बटन दबाइए, मैं आपके परिवार को सूचना दूँगी।",
                "Ye emergency ho sakti hai. Kripya abhi 108 par call karein. Laal SOS button dabaiye, main aapke parivaar ko alert kar dungi.",
            )
            return {"reply": reply, "actions": actions, "language": lang, "urgency": "high"}

        settings = get_settings()
        reply = ""
        if settings.LLM_API_KEY:
            try:
                reply = _run_llm(user, text, history or [], lang)
            except Exception as exc:
                logger.warning("Saathi LLM failed, using fallback router: %s", exc)
                reply = ""
        if not reply:
            reply = _fallback(db, user, actions, text, lang)
        db.commit()
        return {"reply": reply, "actions": actions, "language": lang, "urgency": urgency}
    except Exception:
        db.rollback()
        raise
    finally:
        _ctx.reset(token)


def _run_llm(user: User, text: str, history: list[dict[str, str]], lang: str) -> str:
    settings = get_settings()
    llm = ChatOpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL or None,
        model=settings.LLM_MODEL,
        temperature=0.3,
        max_tokens=400,
        timeout=25.0,
    ).bind_tools(CARE_TOOLS)

    msgs: list[BaseMessage] = [SystemMessage(content=_system_prompt(user, lang))]
    for turn in history[-8:]:
        content = (turn.get("content") or "")[:1000]
        if not content:
            continue
        msgs.append(AIMessage(content=content) if turn.get("role") == "assistant" else HumanMessage(content=content))
    msgs.append(HumanMessage(content=text))

    ai_msg = llm.invoke(msgs)
    for _ in range(4):
        calls = getattr(ai_msg, "tool_calls", None) or []
        if not calls:
            break
        msgs.append(ai_msg)
        for tc in calls:
            fn = CARE_TOOLS_BY_NAME.get(tc.get("name", ""))
            try:
                result: Any = fn.invoke(tc.get("args") or {}) if fn else {"error": "unknown tool"}
            except Exception as exc:
                result = {"error": str(exc)}
            msgs.append(ToolMessage(content=json.dumps(result, default=str), tool_call_id=tc.get("id", "")))
        ai_msg = llm.invoke(msgs)
    content = ai_msg.content if isinstance(ai_msg.content, str) else ""
    return re.sub(r"[*#`_]+", "", content).strip()


def create_sos(db: Session, user: User, reason: str, trigger: str, lat: float | None, lng: float | None) -> SOSAlert:
    return _create_sos(db, user, reason, trigger=trigger, latitude=lat, longitude=lng)


__all__ = ["run_care_agent", "create_sos", "CARE_TOOLS"]
