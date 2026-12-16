import logging
import threading
from typing import Any
from sqlalchemy.orm import Session

from app.services.agent_service import run_triage_agent
from app.services.doctor_match_service import find_matching_doctors, match_specialties_from_text
from app.services.llm_service import detect_message_language
from app.services.metrics_service import (
    record_chat_request,
    record_emergency_flag,
    record_pii_redaction,
)
from app.services.pii_service import pii_redact
from app.services.rag_service import retrieve_medical_knowledge
from app.services.safety_service import (
    EMERGENCY_BANNER_TEXT,
    content_filter,
    emergency_check,
    injection_check,
)

logger = logging.getLogger(__name__)

# Lightweight in-process safety analytics counters (expanded into Prometheus metrics in Feature 8)
SAFETY_ANALYTICS: dict[str, int] = {
    "pii_redactions_total": 0,
    "emergency_flags_total": 0,
    "injection_blocks_total": 0,
    "content_filter_blocks_total": 0,
}


_analytics_lock = threading.Lock()


def _bump(counter: str, amount: int = 1) -> None:
    # `+=` on a shared dict is not atomic across the threads that serve concurrent requests.
    with _analytics_lock:
        SAFETY_ANALYTICS[counter] += amount


def get_safety_analytics() -> dict[str, int]:
    """Return a snapshot of safety guardrail counters."""
    with _analytics_lock:
        return dict(SAFETY_ANALYTICS)


def _retrieval_query(message: str, history: list[dict[str, str]] | None) -> str:
    """Short follow-ups ("3 days", "yes, after meals") only make sense with the earlier symptom text."""
    if len(message.split()) >= 6 or not history:
        return message
    previous_user = [t.get("content", "") for t in history if t.get("role") == "user"][-2:]
    return " ".join([*previous_user, message]).strip()


def run_chat_pipeline(
    db: Session,
    session_id: int,
    raw_message: str,
    language: str = "Auto",
    history: list[dict[str, str]] | None = None,
    rag_context: str = "",
    sources: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Execute safety guardrails before invoking the LangGraph triage agent."""
    # 1. PII Redaction
    clean_text, redaction_count = pii_redact(raw_message)
    if redaction_count > 0:
        _bump("pii_redactions_total", redaction_count)
        record_pii_redaction(redaction_count)
        logger.info(
            "Safety metric: pii_redacted session_id=%s redaction_count=%s",
            session_id,
            redaction_count,
        )

    detected_lang = detect_message_language(clean_text, preferred_language=language)
    effective_lang = "English" if detected_lang in ("Auto", "") else detected_lang
    record_chat_request(effective_lang)

    # 2. Prompt-injection detection
    is_injection, rejection_msg = injection_check(clean_text)
    if is_injection and rejection_msg:
        _bump("injection_blocks_total")
        logger.warning("Safety metric: prompt_injection_blocked session_id=%s", session_id)
        return {
            "clean_message": clean_text,
            "redaction_count": redaction_count,
            "reply": rejection_msg,
            "suggested_specialties": [],
            "suggested_doctors": [],
            "urgency": "low",
            "sources": [],
            "language": effective_lang,
        }

    # 3. Emergency keyword check
    is_emergency, urgency = emergency_check(clean_text)
    if is_emergency or urgency == "high":
        _bump("emergency_flags_total")
        record_emergency_flag()
        logger.warning(
            "Safety metric: emergency_flag_triggered session_id=%s urgency=high",
            session_id,
        )
        specialties = match_specialties_from_text(clean_text)
        doctors = find_matching_doctors(db, specialties, limit=3)
        return {
            "clean_message": clean_text,
            "redaction_count": redaction_count,
            "reply": (
                f"{EMERGENCY_BANNER_TEXT}\n\n"
                "Please call 108 / 112 or go to the nearest emergency room immediately."
            ),
            "suggested_specialties": specialties,
            "suggested_doctors": doctors,
            "urgency": "high",
            "sources": [],
            "language": effective_lang,
        }

    # 4. Content filter (block dosage / prescription / diagnosis requests)
    is_blocked, filter_msg = content_filter(clean_text, effective_lang)
    if is_blocked and filter_msg:
        _bump("content_filter_blocks_total")
        logger.info("Safety metric: content_filter_blocked session_id=%s", session_id)
        specialties = match_specialties_from_text(clean_text)
        doctors = find_matching_doctors(db, specialties, limit=3)
        return {
            "clean_message": clean_text,
            "redaction_count": redaction_count,
            "reply": filter_msg,
            "suggested_specialties": specialties,
            "suggested_doctors": doctors,
            "urgency": "low",
            "sources": [],
            "language": effective_lang,
        }

    # 5. Retrieve RAG knowledge chunks before calling the LangGraph agent
    if not rag_context:
        rag_context, retrieved_sources = retrieve_medical_knowledge(
            db, _retrieval_query(clean_text, history), limit=3
        )
        sources = sources or retrieved_sources

    # End the read-only transaction so this request's pooled DB connection is returned before the
    # LLM call (which can take 10+ seconds). The agent's tools open their own short sessions.
    db.commit()

    # 6. LangGraph Agent execution
    agent_result = run_triage_agent(
        db=db,
        session_id=session_id,
        user_message=clean_text,
        language=language,
        history=history,
        rag_context=rag_context,
        sources=sources or [],
    )
    if agent_result.get("urgency") == "high":
        _bump("emergency_flags_total")
        record_emergency_flag()
        logger.warning("Safety metric: agent_emergency_flag session_id=%s", session_id)

    return {
        "clean_message": clean_text,
        "redaction_count": redaction_count,
        **agent_result,
    }
