from contextvars import ContextVar
from datetime import date
import json
import logging
import re
import time
from typing import Any, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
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
    _extract_json_and_clean_reply,
    detect_message_language,
)
from app.services.metrics_service import observe_llm_latency
from app.services.safety_service import EMERGENCY_BANNER_TEXT, emergency_check

logger = logging.getLogger(__name__)
settings = get_settings()

_db_ctx: ContextVar[Session | None] = ContextVar("agent_db_session", default=None)


def _get_session() -> tuple[Session, bool]:
    """Return active request DB session or create a short-lived fallback session."""
    db = _db_ctx.get()
    if db is not None:
        return db, False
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
        return "high"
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
    """Build strict language and medical-safety prompt for the LangGraph agent."""
    if requested_language in ("English", "Hindi", "Hinglish"):
        language_rule = (
            f"Respond ONLY in {requested_language}. "
            "Do not switch languages unless the user's selected language is Auto."
        )
    else:
        language_rule = (
            "Automatically detect the exact language, dialect, and script of the user's latest message "
            "and respond ONLY in that same language and script (e.g. Hinglish in Latin letters if user wrote Hinglish, "
            "Hindi in Devanagari if Devanagari, Spanish if Spanish, English if English). "
            f"(Language hint: {effective_language}.)"
        )

    rag_block = ""
    if rag_context.strip():
        rag_block = (
            "\n\nRelevant verified medical knowledge:\n"
            f"{rag_context.strip()}\n"
            "When referencing facts from these snippets, cite them explicitly (e.g., 'Based on MedlinePlus: ...')."
        )

    return (
        "You are a warm, empathetic female AI medical triage assistant at MediCare AI Hospital. "
        f"{language_rule} "
        "Do NOT diagnose or prescribe medicines or dosages. "
        "IMPORTANT TWO-STEP TRIAGE RULE:\n"
        "1. CLARIFY FIRST (NO DOCTORS YET): If the patient's message is a greeting, vague, or lacks clear clinical details "
        "(such as symptom duration, severity, exact location, or accompanying symptoms), ONLY ask 2-3 clear, friendly clarifying questions. "
        "Do NOT recommend any specialty or doctor yet, do NOT call `search_doctors`, and set "
        '"needs_clarification": true and "suggested_specialties": [] in the trailing JSON.\n'
        "2. SUGGEST DOCTORS ONLY WHEN CLEAR: Once the patient has provided clear symptom details (either upfront or after answering your questions), "
        "give brief triage guidance, you may call tools (`search_doctors`, `check_doctor_availability`, `get_consultation_fee`, `detect_emergency`) when helpful, "
        f"suggest 1-2 specialist types from this exact canonical English list: {CANONICAL_SPECIALTIES}, "
        'and set "needs_clarification": false with "suggested_specialties": ["..."].\n'
        "At the very end of your final answer, append ONLY this JSON block using canonical English specialty names:\n"
        '{ "needs_clarification": true|false, "suggested_specialties": ["..."], "urgency": "low|medium|high" }'
        f"{rag_block}"
    )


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
            temperature=0.3,
            max_tokens=700,
            timeout=20.0,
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
        return {"raw_llm_reply": content.strip()}
    except Exception as exc:
        logger.warning("LangGraph LLM step failed, using deterministic fallback: %s", exc)
        return {"raw_llm_reply": ""}


def _extract_clarification_flag(raw_reply: str) -> bool:
    """Return True if the LLM trailing JSON indicates more clarification is needed before suggesting doctors."""
    match = re.search(
        r"```(?:json)?\s*(\{.*?\})\s*```|(\{[^{}]*\"suggested_specialties\"[^{}]*\})\s*$",
        raw_reply,
        re.DOTALL,
    )
    if not match:
        return False
    json_str = match.group(1) or match.group(2)
    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError:
        return False
    if parsed.get("needs_clarification") is True:
        return True
    specs = parsed.get("suggested_specialties")
    if isinstance(specs, list) and len(specs) == 0:
        return True
    return False


def _suggest_specialty_node(state: AgentState) -> dict[str, Any]:
    """Node 3: Extract structured specialties & urgency from LLM output or keyword matcher."""
    raw = state.get("raw_llm_reply", "").strip()
    if raw:
        needs_clarification = _extract_clarification_flag(raw)
        clean_reply, specialties, llm_urgency = _extract_json_and_clean_reply(
            raw, state["user_message"]
        )
        final_urgency = "high" if state.get("urgency") == "high" else llm_urgency
        if needs_clarification and final_urgency != "high":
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

    if not has_clear_symptom_signal(combined_text):
        if lang_key == "Hindi":
            ask_reply = (
                "नमस्ते! मैं आपकी मदद करने के लिए यहाँ हूँ। कृपया मुझे अपने लक्षणों के बारे में थोड़ा स्पष्ट बताएं:\n"
                "1. आपको शरीर के किस हिस्से में दर्द या परेशानी हो रही है?\n"
                "2. यह समस्या कब से है और कितनी तेज है?\n"
                "3. क्या इसके साथ बुखार, चक्कर या कोई अन्य लक्षण भी हैं?"
            )
        elif lang_key == "Hinglish":
            ask_reply = (
                "Hello! Main aapki madad karne ke liye yahan hoon. Kripya apne symptoms clearly batayein:\n"
                "1. Aapko kis jagah par dard ya problem ho rahi hai?\n"
                "2. Yeh problem kab se hai aur kitni tez hai?\n"
                "3. Kya iske saath bukhar, chakkar ya koi aur symptom bhi hai?"
            )
        else:
            ask_reply = (
                "Hello! I'm here to help guide you to the right specialist. Could you please share a few details first?\n"
                "1. What specific symptoms are you experiencing and where?\n"
                "2. How long have you had these symptoms, and how severe are they (1–10)?\n"
                "3. Are you noticing any other symptoms like fever, nausea, or dizziness?"
            )
        return {
            "reply": ask_reply,
            "suggested_specialties": [],
            "suggested_doctors": [],
            "needs_clarification": True,
        }

    # Even when a symptom keyword is present, if this is a short first message with no prior clarification,
    # ask clarifying questions first before recommending doctors.
    has_prior_assistant = any(t.get("role") == "assistant" for t in history)
    if not has_prior_assistant and len(state["user_message"].split()) < 8:
        if lang_key == "Hindi":
            clarify_reply = (
                "आपके लक्षण समझने के लिए कृपया ये बातें बताएं ताकि मैं सही डॉक्टर सुझा सकूँ:\n"
                "1. यह समस्या कितने दिनों से है?\n"
                "2. 1 से 10 के पैमाने पर तकलीफ कितनी है?\n"
                "3. क्या इसके साथ कोई और लक्षण (जैसे बुखार, चक्कर या कमजोरी) भी हैं?"
            )
        elif lang_key == "Hinglish":
            clarify_reply = (
                "Aapke symptoms achhe se samajhne ke liye kripya yeh details batayein:\n"
                "1. Yeh problem kitne dino se ho rahi hai?\n"
                "2. 1 se 10 ke scale par dard ya takleef kitni hai?\n"
                "3. Kya iske saath bukhar, chakkar ya koi aur symptom bhi feel ho raha hai?"
            )
        else:
            clarify_reply = (
                "To recommend the right specialist for you, could you clarify a few details first?\n"
                "1. How long have you been experiencing this?\n"
                "2. How severe is it on a scale of 1 to 10?\n"
                "3. Do you have any accompanying symptoms like fever, dizziness, or nausea?"
            )
        return {
            "reply": clarify_reply,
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

    return builder.compile(checkpointer=MemorySaver())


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
    token = _db_ctx.set(db)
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
        result = _triage_graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": f"chat-session-{session_id}"}},
        )
        return {
            "reply": result.get("reply", ""),
            "suggested_specialties": result.get("suggested_specialties", ["General Physician"]),
            "suggested_doctors": result.get("suggested_doctors", []),
            "urgency": result.get("urgency", "low"),
            "sources": result.get("sources", []),
            "language": result.get("effective_language", "English"),
        }
    finally:
        _db_ctx.reset(token)
