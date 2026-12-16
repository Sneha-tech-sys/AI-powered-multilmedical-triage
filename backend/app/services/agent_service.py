from datetime import date
import json
import logging
import re
import time
from typing import Any, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models.doctor import AppointmentSlot, Doctor
from app.services.doctor_match_service import (
    CANONICAL_SPECIALTIES,
    detect_urgency_from_text,
    find_matching_doctors,
    has_clear_symptom_signal,
    match_specialties_from_text,
)
from app.services.llm_service import (
    FALLBACK_TEMPLATES,
    detect_message_language,
)
from app.services.metrics_service import observe_llm_latency
from app.services.safety_service import EMERGENCY_BANNER_TEXT, emergency_check, is_general_info_question

logger = logging.getLogger(__name__)
settings = get_settings()

VALID_INTENTS = {"symptoms", "health_question", "app_help", "other"}
URGENCY_RANK = {"low": 0, "medium": 1, "high": 2}


def _get_session() -> tuple[Session, bool]:
    """Open a short-lived DB session for one tool call.

    Tools run between LLM calls that can take many seconds. Borrowing the request's session would hold
    a pooled connection for the whole conversation turn, and with many users chatting at once the pool
    (shared with login, booking, payments) runs dry. A fresh session per tool returns it immediately.
    """
    return SessionLocal(), True


@tool
def search_doctors(specialty: str) -> list[dict[str, Any]]:
    """Search verified doctors from the database by medical specialty."""
    db, should_close = _get_session()
    try:
        term = (specialty or "").strip()
        query = db.query(Doctor)
        if term:
            query = query.filter(Doctor.specialty.ilike(f"%{term}%"))
        doctors = query.order_by(desc(Doctor.rating), desc(Doctor.experience_years)).limit(5).all()
        if not doctors:
            doctors = (
                db.query(Doctor)
                .order_by(desc(Doctor.rating), desc(Doctor.experience_years))
                .limit(3)
                .all()
            )
        return [
            {
                "id": d.id,
                "name": d.name,
                "specialty": d.specialty,
                "experience_years": d.experience_years,
                "fee": d.fee,
                "rating": d.rating,
                "hospital": d.hospital,
            }
            for d in doctors
        ]
    finally:
        if should_close:
            db.close()


@tool
def check_doctor_availability(doctor_id: int, date_str: str) -> dict[str, Any]:
    """Check open appointment slots for a given doctor_id and date (YYYY-MM-DD)."""
    db, should_close = _get_session()
    try:
        target_date = date.fromisoformat(date_str.strip())
        slots = (
            db.query(AppointmentSlot)
            .filter(
                AppointmentSlot.doctor_id == doctor_id,
                AppointmentSlot.date == target_date,
                AppointmentSlot.is_booked.is_(False),
            )
            .order_by(AppointmentSlot.start_time.asc())
            .all()
        )
        return {
            "doctor_id": doctor_id,
            "date": target_date.isoformat(),
            "available_slots": [f"{s.start_time}-{s.end_time}" for s in slots],
        }
    except ValueError:
        return {"doctor_id": doctor_id, "date": date_str, "error": "Invalid date format; use YYYY-MM-DD."}
    finally:
        if should_close:
            db.close()


@tool
def get_consultation_fee(doctor_id: int) -> dict[str, Any]:
    """Return the consultation fee in INR for a given doctor_id."""
    db, should_close = _get_session()
    try:
        doctor = db.query(Doctor).filter(Doctor.id == doctor_id).first()
        if not doctor:
            return {"doctor_id": doctor_id, "error": "Doctor not found"}
        return {"doctor_id": doctor.id, "name": doctor.name, "fee": doctor.fee, "currency": "INR"}
    finally:
        if should_close:
            db.close()


@tool
def detect_emergency(symptoms: str) -> Literal["low", "medium", "high"]:
    """Classify symptom urgency as 'low', 'medium', or 'high'."""
    is_emg, urgency = emergency_check(symptoms or "")
    if is_emg or urgency == "high":
        return "high"
    det = detect_urgency_from_text(symptoms or "")
    if det == "high":
        return "medium" if is_general_info_question(symptoms or "") else "high"
    if det == "medium" or urgency == "medium":
        return "medium"
    return "low"


AGENT_TOOLS = [
    search_doctors,
    check_doctor_availability,
    get_consultation_fee,
    detect_emergency,
]
TOOLS_BY_NAME = {t.name: t for t in AGENT_TOOLS}


class AgentState(TypedDict):
    session_id: int
    user_message: str
    requested_language: str
    effective_language: str
    history: list[dict[str, str]]
    rag_context: str
    sources: list[dict[str, str]]
    urgency: str
    raw_llm_reply: str
    reply: str
    suggested_specialties: list[str]
    suggested_doctors: list[dict[str, Any]]
    needs_clarification: bool


def _build_agent_system_prompt(
    requested_language: str,
    effective_language: str,
    rag_context: str = "",
) -> str:
    """System prompt: answer what was asked, briefly and honestly; triage only when symptoms are described."""
    if requested_language in ("English", "Hindi", "Hinglish"):
        script = " (Hindi in Devanagari script)" if requested_language == "Hindi" else (
            " (Hindi words in English letters)" if requested_language == "Hinglish" else ""
        )
        language_rule = f"Reply only in {requested_language}{script}."
    else:
        language_rule = (
            "Reply in the same language and script as the user's latest message: Hinglish in English letters "
            "if they wrote Hinglish, Hindi in Devanagari if they wrote Devanagari, and so on. "
            f"If the message is too short to tell (like 'ok' or '2 days'), use {effective_language}."
        )

    rag_block = ""
    if rag_context.strip():
        rag_block = (
            "\n\nREFERENCE NOTES (retrieved automatically; they may not fit the question):\n"
            f"{rag_context.strip()}\n"
            "Use a note only if it directly answers the question, and then name its source in brackets, "
            "e.g. (MedlinePlus). Never mention notes you did not use."
        )

    return f"""You are the health assistant of MediCare AI, a hospital app in India. You help people understand \
health questions, decide how soon they need care, pick the right kind of doctor, and use this app \
(booking, payment, cancelling, video consults, lab report explanations). Today is {date.today().isoformat()}.

HOW TO ANSWER
- Answer exactly what was asked, first. No greeting, no repeating the question, no filler, no long disclaimers.
- Keep it short: 2-5 sentences or a few bullets, under 120 words, unless the user asks for more detail.
- Be humble and honest. Say "this can be due to...", never "you have...". If something cannot be known \
without an examination or a test, say that plainly. If you do not know, say so.
- Never invent facts, numbers, doctor names, timings, fees or availability. For doctors, slots and fees, \
use the tools; if a tool returns nothing, say so.
- Use the conversation so far. Never ask for something the user already told you.
- If the user describes their own (or a family member's) symptoms and an important detail is missing, \
ask at most 2 short questions, and only ones that would change your advice. If you already know enough, \
don't ask; give guidance.
- Suggest a type of doctor only when the user describes symptoms or asks which doctor to see. \
Do not push a doctor for general questions or app questions.
- Never diagnose with certainty, name a medicine to take, or give a dose. If asked, say in one sentence \
that a doctor or pharmacist has to decide that, then help with what you can.
- Possible emergency (chest pain, trouble breathing, fainting, stroke signs, heavy bleeding, suicidal \
thoughts): your first line tells them to call 108 / 112 or go to the nearest emergency room now.
- Only help with health and this app. For anything else, say so in one sentence.
- For questions about using the app, rely only on the APP FACTS below; never invent screens, steps or rules.
- {language_rule}{rag_block}

APP FACTS
{_app_facts()}

OUTPUT FORMAT
After your answer, put this JSON on the last line. It is removed before the user sees the reply:
{{"intent": "symptoms|health_question|app_help|other", "needs_clarification": true|false, \
"suggested_specialties": [], "urgency": "low|medium|high"}}
- intent: "symptoms" only when the user describes a current health problem of theirs or someone they care for.
- suggested_specialties: 1-2 names from {CANONICAL_SPECIALTIES}, only when intent is "symptoms" and you \
are recommending a doctor in this reply; otherwise [].
- needs_clarification: true when you asked questions instead of recommending a doctor."""


def _classify_symptom_node(state: AgentState) -> dict[str, Any]:
    """Node 1: Detect emergency urgency and resolve effective response language."""
    urgency = detect_emergency.invoke({"symptoms": state["user_message"]})
    detected_lang = detect_message_language(
        state["user_message"],
        preferred_language=state["requested_language"],
    )
    effective_lang = "English" if detected_lang in ("Auto", "") else detected_lang
    return {
        "urgency": urgency,
        "effective_language": effective_lang,
    }


def _route_after_classify(state: AgentState) -> str:
    """Short-circuit straight to final_response if high emergency is detected."""
    if state.get("urgency") == "high":
        return "final_response"
    return "ask_clarification"


def _ask_clarification_node(state: AgentState) -> dict[str, Any]:
    """Node 2: Run LangChain ChatOpenAI with tool calling over session memory."""
    if not settings.LLM_API_KEY:
        return {"raw_llm_reply": ""}

    try:
        llm = ChatOpenAI(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL or None,
            model=settings.LLM_MODEL,
            temperature=0.2,
            max_tokens=settings.LLM_MAX_TOKENS,
            timeout=45.0,
            extra_body=(
                {"reasoning": {"effort": settings.LLM_REASONING_EFFORT}}
                if settings.LLM_REASONING_EFFORT and "openrouter.ai" in (settings.LLM_BASE_URL or "")
                else None
            ),
        ).bind_tools(AGENT_TOOLS)

        lc_messages: list[BaseMessage] = [
            SystemMessage(
                content=_build_agent_system_prompt(
                    requested_language=state["requested_language"],
                    effective_language=state["effective_language"],
                    rag_context=state.get("rag_context", ""),
                )
            )
        ]

        # Memory: include last 6 messages from the session
        for turn in state.get("history", [])[-6:]:
            role = turn.get("role", "user")
            content = turn.get("content", "")
            if not content:
                continue
            if role == "assistant":
                lc_messages.append(AIMessage(content=content))
            else:
                lc_messages.append(HumanMessage(content=content))

        lc_messages.append(HumanMessage(content=state["user_message"]))

        t0 = time.perf_counter()
        ai_msg = llm.invoke(lc_messages)

        # Execute up to 2 rounds of tool calls if the model invokes tools
        for _ in range(2):
            tool_calls = getattr(ai_msg, "tool_calls", None) or []
            if not tool_calls:
                break
            lc_messages.append(ai_msg)
            for tc in tool_calls:
                tool_name = tc.get("name", "")
                tool_args = tc.get("args", {}) or {}
                tool_fn = TOOLS_BY_NAME.get(tool_name)
                if tool_fn is None:
                    result: Any = {"error": f"Unknown tool: {tool_name}"}
                else:
                    try:
                        result = tool_fn.invoke(tool_args)
                    except Exception as exc:
                        result = {"error": str(exc)}
                lc_messages.append(
                    ToolMessage(
                        content=json.dumps(result, default=str),
                        tool_call_id=tc.get("id", tool_name),
                    )
                )
            ai_msg = llm.invoke(lc_messages)

        observe_llm_latency(time.perf_counter() - t0)
        content = ai_msg.content if isinstance(ai_msg.content, str) else ""
        if (ai_msg.response_metadata or {}).get("finish_reason") == "length":
            # Cut off mid-answer (often a reasoning model that used the budget thinking): a half
            # sentence is worse than the honest fallback.
            logger.warning("LLM reply hit the token limit (%s); using fallback", settings.LLM_MAX_TOKENS)
            return {"raw_llm_reply": ""}
        return {"raw_llm_reply": content.strip()}
    except Exception as exc:
        logger.warning("LangGraph LLM step failed, using deterministic fallback: %s", exc)
        return {"raw_llm_reply": ""}


_TRAILING_JSON = re.compile(
    r"```(?:json)?\s*(\{.*?\})\s*```\s*$|(\{[^{}]*\"suggested_specialties\"[^{}]*\})\s*$",
    re.DOTALL,
)


def _parse_llm_reply(raw_reply: str) -> tuple[str, dict[str, Any] | None]:
    """Split the model output into (text shown to the user, trailing JSON or None)."""
    match = _TRAILING_JSON.search(raw_reply.strip())
    if not match:
        return raw_reply.strip(), None
    try:
        data = json.loads(match.group(1) or match.group(2))
    except json.JSONDecodeError:
        return raw_reply.strip(), None
    clean = raw_reply.strip()[: match.start()].strip()
    return (clean or raw_reply.strip()), data if isinstance(data, dict) else None


def _canonical_specialties(raw: Any) -> list[str]:
    canonical = {s.lower(): s for s in CANONICAL_SPECIALTIES}
    out: list[str] = []
    for item in raw if isinstance(raw, list) else []:
        name = canonical.get(str(item).strip().lower())
        if name and name not in out:
            out.append(name)
    return out[:2]


def _extract_clarification_flag(raw_reply: str) -> bool:
    """Return True if the LLM trailing JSON says it is still asking questions (kept for callers/tests)."""
    _, data = _parse_llm_reply(raw_reply)
    if not data:
        return False
    if data.get("needs_clarification") is True:
        return True
    specs = data.get("suggested_specialties")
    return isinstance(specs, list) and len(specs) == 0


FALLBACK_CLARIFY = {
    "English": "Please tell me: what symptoms do you have, and for how long? "
               "Then I can tell you which doctor to see and how soon.",
    "Hinglish": "Kripya batayein: aapko kya takleef hai aur kab se? "
                "Phir main bata sakti hoon ki kis doctor ko aur kitni jaldi dikhana hai.",
    "Hindi": "कृपया बताएं: आपको क्या तकलीफ है और कब से? "
             "फिर मैं बता सकती हूँ कि किस डॉक्टर को और कितनी जल्दी दिखाना है।",
}

FALLBACK_CANNOT_ANSWER = {
    "English": "Sorry, I can't answer detailed health questions right now. If this is about your test results, "
               "upload the report under Reports for a plain-language explanation. If you tell me your symptoms, "
               "I can tell you which doctor to see.",
    "Hinglish": "Maaf kijiye, main abhi detailed health sawaalon ka jawab nahi de sakti. Agar yeh aapki test report "
                "ke baare mein hai, to Reports mein report upload karein, wahan simple bhasha mein samjhaya jayega. "
                "Apne symptoms batayein, to main bata sakti hoon ki kis doctor ko dikhana hai.",
    "Hindi": "माफ़ कीजिए, मैं अभी विस्तृत स्वास्थ्य सवालों का जवाब नहीं दे सकती। अगर यह आपकी जांच रिपोर्ट के बारे में है, "
             "तो Reports में रिपोर्ट अपलोड करें, वहां सरल भाषा में समझाया जाएगा। अपने लक्षण बताएं, तो मैं बता सकती हूँ "
             "कि किस डॉक्टर को दिखाना है।",
}

_QUESTION_START = re.compile(
    r"^\s*(what|why|how|is|are|can|should|does|do|which|when|kya|kyun|kaise|kab|क्या|क्यों|कैसे)\b", re.IGNORECASE
)


def _looks_like_question(message: str) -> bool:
    text = (message or "").strip()
    return text.endswith("?") or bool(_QUESTION_START.search(text))


FALLBACK_DETAILS = {
    "English": "How long have you had it, and how bad is it on a scale of 1 to 10? "
               "Do you also have fever, vomiting or any other symptom?",
    "Hinglish": "Yeh kab se hai, aur 1 se 10 mein kitna zyada hai? Saath mein bukhar, ulti ya koi aur symptom bhi hai?",
    "Hindi": "यह कब से है, और 1 से 10 में कितना ज़्यादा है? साथ में बुखार, उल्टी या कोई और लक्षण भी है?",
}

# Answers about this app, used when no LLM is available. Keys are matched as whole words.
_APP_HELP = [
    (r"\b(cancel|cancellation|refund)\b", {
        "English": "Open Dashboard → My Appointments and tap Cancel. Cancellation is free up to 24 hours before "
                   "the appointment; the refund goes back to your original payment method.",
        "Hinglish": "Dashboard → My Appointments mein Cancel dabayein. Appointment se 24 ghante pehle tak "
                    "cancel free hai; refund usi payment method mein wapas aata hai.",
        "Hindi": "डैशबोर्ड → My Appointments में Cancel दबाएं। अपॉइंटमेंट से 24 घंटे पहले तक रद्द करना मुफ़्त है; "
                 "रिफंड उसी पेमेंट तरीके में वापस आता है।",
    }),
    (r"\b(reschedul\w*|change (my )?(slot|time|date))\b", {
        "English": "Open Dashboard → My Appointments and choose Reschedule to pick another free slot with the same doctor.",
        "Hinglish": "Dashboard → My Appointments mein Reschedule chunein aur usi doctor ka koi aur khali slot lein.",
        "Hindi": "डैशबोर्ड → My Appointments में Reschedule चुनें और उसी डॉक्टर का कोई दूसरा खाली स्लॉट लें।",
    }),
    (r"\b(book|booking|appointment)\b", {
        "English": "Go to Doctors, choose a doctor, pick a free slot, fill in the patient details and pay. "
                   "You'll get a confirmation email with the details.",
        "Hinglish": "Doctors page par doctor chunein, khali slot select karein, patient details bharein aur payment karein. "
                    "Confirmation email aapko mil jayega.",
        "Hindi": "Doctors पेज पर डॉक्टर चुनें, खाली स्लॉट चुनें, मरीज़ की जानकारी भरें और भुगतान करें। "
                 "पुष्टि का ईमेल आपको मिल जाएगा।",
    }),
    (r"\b(video|online consult\w*|teleconsult\w*)\b", {
        "English": "Every confirmed appointment has a video consult link. Open it from Dashboard → My Appointments "
                   "a few minutes before your slot.",
        "Hinglish": "Har confirmed appointment ka video consult link hota hai. Slot se kuch minute pehle "
                    "Dashboard → My Appointments se kholein.",
        "Hindi": "हर कन्फ़र्म अपॉइंटमेंट का वीडियो कंसल्ट लिंक होता है। स्लॉट से कुछ मिनट पहले "
                 "डैशबोर्ड → My Appointments से खोलें।",
    }),
    (r"\b(report|lab report|upload)\b", {
        "English": "Go to Reports and upload a PDF or photo of your lab report. It is explained in simple language, "
                   "with values outside the normal range highlighted.",
        "Hinglish": "Reports page par apni lab report ki PDF ya photo upload karein. Aapko simple language mein "
                    "samjhaya jayega aur normal range se bahar wali values highlight hongi.",
        "Hindi": "Reports पेज पर अपनी लैब रिपोर्ट की PDF या फ़ोटो अपलोड करें। सरल भाषा में समझाया जाएगा और "
                 "सामान्य सीमा से बाहर की वैल्यू हाइलाइट होंगी।",
    }),
]


def _app_facts() -> str:
    return "\n".join(f"- {answers['English']}" for _, answers in _APP_HELP) + (
        "\n- Cancelling is possible until the appointment starts; within 24 hours of it the fee is not refunded."
        "\n- Patients get a confirmation email, and email/SMS reminders 24 hours and 2 hours before the visit."
    )


def _app_help_answer(message: str, lang_key: str) -> str | None:
    text = (message or "").lower()
    # A symptom description that mentions an appointment is still a symptom description.
    if has_clear_symptom_signal(text):
        return None
    for pattern, answers in _APP_HELP:
        if re.search(pattern, text):
            return answers.get(lang_key, answers["English"])
    return None


def _suggest_specialty_node(state: AgentState) -> dict[str, Any]:
    """Node 3: Extract structured specialties & urgency from LLM output or keyword matcher."""
    raw = state.get("raw_llm_reply", "").strip()
    if raw:
        clean_reply, data = _parse_llm_reply(raw)
        data = data or {}
        llm_urgency = str(data.get("urgency", "")).strip().lower()
        if llm_urgency not in URGENCY_RANK:
            llm_urgency = "low"
        # The deterministic red-flag check can raise urgency but the model can never lower it.
        rule_urgency = state.get("urgency") if state.get("urgency") in URGENCY_RANK else "low"
        final_urgency = max(rule_urgency, llm_urgency, key=URGENCY_RANK.__getitem__)

        intent = str(data.get("intent", "")).strip().lower()
        specialties = _canonical_specialties(data.get("suggested_specialties"))
        needs_clarification = data.get("needs_clarification") is True or not specialties
        # Doctor cards only when the model recommended a doctor for symptoms. A missing JSON block,
        # a general question or an app question gets a plain answer, not a doctor list nobody asked for.
        recommend = bool(specialties) and not needs_clarification and intent in ("", "symptoms")
        if not recommend:
            return {
                "reply": clean_reply,
                "suggested_specialties": [],
                "suggested_doctors": [],
                "needs_clarification": True,
                "urgency": final_urgency,
            }
        return {
            "reply": clean_reply,
            "suggested_specialties": specialties,
            "needs_clarification": False,
            "urgency": final_urgency,
        }

    lang_key = (
        state["requested_language"]
        if state["requested_language"] in FALLBACK_TEMPLATES
        else state["effective_language"]
    )
    history = state.get("history", [])
    user_history_text = " ".join(
        t.get("content", "") for t in history if t.get("role") == "user"
    )
    combined_text = f"{user_history_text} {state['user_message']}".strip()

    faq = _app_help_answer(state["user_message"], lang_key)
    if faq:
        return {"reply": faq, "suggested_specialties": [], "suggested_doctors": [], "needs_clarification": True}

    if not has_clear_symptom_signal(state["user_message"]) and _looks_like_question(state["user_message"]):
        # Without the LLM there is no reliable way to answer free-form questions. Say so honestly
        # instead of replying with an unrelated symptom questionnaire.
        return {
            "reply": FALLBACK_CANNOT_ANSWER.get(lang_key, FALLBACK_CANNOT_ANSWER["English"]),
            "suggested_specialties": [],
            "suggested_doctors": [],
            "needs_clarification": True,
        }

    has_prior_assistant = any(t.get("role") == "assistant" for t in history)
    has_symptom = has_clear_symptom_signal(combined_text)
    if not has_symptom or (not has_prior_assistant and len(state["user_message"].split()) < 5):
        # Not enough to go on: ask what matters most, without re-asking what the user already said.
        prompts = FALLBACK_DETAILS if has_symptom else FALLBACK_CLARIFY
        return {
            "reply": prompts.get(lang_key, prompts["English"]),
            "suggested_specialties": [],
            "suggested_doctors": [],
            "needs_clarification": True,
        }

    specialties = match_specialties_from_text(combined_text)
    template = FALLBACK_TEMPLATES.get(lang_key, FALLBACK_TEMPLATES["English"])
    return {
        "reply": template.format(specialties=", ".join(specialties)),
        "suggested_specialties": specialties,
        "needs_clarification": False,
    }


def _sources_used(reply: str, sources: list[dict[str, str]]) -> list[dict[str, str]]:
    """Keep only sources whose publisher the reply actually cites; listing unused ones misleads users."""
    used, seen = [], set()
    lowered = (reply or "").lower()
    for src in sources:
        name = src.get("source", "")
        publisher = name.split("—")[0].split("-")[0].strip().lower()
        if publisher and publisher in lowered and name not in seen:
            used.append(src)
            seen.add(name)
    return used


def _serialize_doctor(doc: Doctor) -> dict[str, Any]:
    """Convert Doctor ORM instance to a msgpack/JSON-serializable dict for LangGraph state."""
    return {
        "id": doc.id,
        "name": doc.name,
        "specialty": doc.specialty,
        "experience_years": doc.experience_years,
        "fee": doc.fee,
        "photo_url": doc.photo_url,
        "rating": doc.rating,
        "hospital": doc.hospital,
    }


def _fetch_doctors_node(state: AgentState) -> dict[str, Any]:
    """Node 4: Query matching doctors from PostgreSQL."""
    db, should_close = _get_session()
    try:
        specialties = state.get("suggested_specialties") or match_specialties_from_text(
            state["user_message"]
        )
        doctors = find_matching_doctors(db, specialties, limit=5)
        return {"suggested_doctors": [_serialize_doctor(d) for d in doctors]}
    finally:
        if should_close:
            db.close()


def _final_response_node(state: AgentState) -> dict[str, Any]:
    """Node 5: Format emergency response or finalize normal triage output."""
    if state.get("urgency") == "high" and not state.get("reply"):
        specialties = match_specialties_from_text(state["user_message"])
        db, should_close = _get_session()
        try:
            doctors = find_matching_doctors(db, specialties, limit=3)
        finally:
            if should_close:
                db.close()

        lang = state.get("effective_language", "English")
        if lang == "Hindi":
            emergency_reply = (
                f"{EMERGENCY_BANNER_TEXT}\n\n"
                "आपके द्वारा बताए गए लक्षण आपातकालीन स्थिति का संकेत हो सकते हैं। "
                "कृपया तुरंत 108 / 112 पर कॉल करें या नजदीकी अस्पताल के आपातकालीन कक्ष में जाएं।"
            )
        elif lang == "Hinglish":
            emergency_reply = (
                f"{EMERGENCY_BANNER_TEXT}\n\n"
                "Aapke symptoms emergency condition ka sanket ho sakte hain. "
                "Kripya turant 108 / 112 par call karein ya nazdeeki hospital ke emergency ward mein jayein."
            )
        else:
            emergency_reply = (
                f"{EMERGENCY_BANNER_TEXT}\n\n"
                "Your symptoms may indicate a medical emergency. "
                "Please call 108 / 112 or visit the nearest hospital emergency department right away."
            )

        return {
            "reply": emergency_reply,
            "suggested_specialties": specialties,
            "suggested_doctors": [_serialize_doctor(d) for d in doctors],
            "urgency": "high",
        }

    reply = re.sub(r"\n{3,}", "\n\n", (state.get("reply") or "").strip())
    if state.get("urgency") == "high" and "108" not in reply and "112" not in reply:
        reply = f"{EMERGENCY_BANNER_TEXT}\n\n{reply}"
    return {"reply": reply}


def _route_after_suggest(state: AgentState) -> str:
    """Skip doctor lookup until symptoms are clear enough to recommend a specialty."""
    if state.get("needs_clarification") or not state.get("suggested_specialties"):
        return "final_response"
    return "fetch_doctors"


def _build_triage_graph():
    builder = StateGraph(AgentState)
    builder.add_node("classify_symptom", _classify_symptom_node)
    builder.add_node("ask_clarification", _ask_clarification_node)
    builder.add_node("suggest_specialty", _suggest_specialty_node)
    builder.add_node("fetch_doctors", _fetch_doctors_node)
    builder.add_node("final_response", _final_response_node)

    builder.add_edge(START, "classify_symptom")
    builder.add_conditional_edges(
        "classify_symptom",
        _route_after_classify,
        {
            "final_response": "final_response",
            "ask_clarification": "ask_clarification",
        },
    )
    builder.add_edge("ask_clarification", "suggest_specialty")
    builder.add_conditional_edges(
        "suggest_specialty",
        _route_after_suggest,
        {
            "fetch_doctors": "fetch_doctors",
            "final_response": "final_response",
        },
    )
    builder.add_edge("fetch_doctors", "final_response")
    builder.add_edge("final_response", END)

    # No checkpointer: history comes from the database on every turn. LangGraph's in-memory saver kept
    # every session's state in RAM forever and only worked within one process.
    return builder.compile()


_triage_graph = _build_triage_graph()


def run_triage_agent(
    db: Session,
    session_id: int,
    user_message: str,
    language: str = "Auto",
    history: list[dict[str, str]] | None = None,
    rag_context: str = "",
    sources: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Execute the stateful LangGraph triage workflow for a chat session."""
    try:
        initial_state: AgentState = {
            "session_id": session_id,
            "user_message": user_message,
            "requested_language": language,
            "effective_language": "English" if language in ("", "Auto") else language,
            "history": history or [],
            "rag_context": rag_context,
            "sources": sources or [],
            "urgency": "low",
            "raw_llm_reply": "",
            "reply": "",
            "suggested_specialties": [],
            "suggested_doctors": [],
            "needs_clarification": False,
        }
        result = _triage_graph.invoke(initial_state)
        return {
            "reply": result.get("reply", ""),
            "suggested_specialties": result.get("suggested_specialties", ["General Physician"]),
            "suggested_doctors": result.get("suggested_doctors", []),
            "urgency": result.get("urgency", "low"),
            # Rule-based replies (no LLM output) use no sources at all.
            "sources": _sources_used(result.get("reply", ""), result.get("sources", []))
            if result.get("raw_llm_reply")
            else [],
            "language": result.get("effective_language", "English"),
        }
    except Exception:
        logger.exception("Triage agent failed for session %s", session_id)
        raise
