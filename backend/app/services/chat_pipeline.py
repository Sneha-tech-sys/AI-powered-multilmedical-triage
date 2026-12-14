import logging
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


def get_safety_analytics() -> dict[str, int]:
    """Return a snapshot of safety guardrail counters."""
    return dict(SAFETY_ANALYTICS)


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
        SAFETY_ANALYTICS["pii_redactions_total"] += redaction_count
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
        SAFETY_ANALYTICS["injection_blocks_total"] += 1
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
        SAFETY_ANALYTICS["emergency_flags_total"] += 1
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
    is_blocked, filter_msg = content_filter(clean_text)
    if is_blocked and filter_msg:
        SAFETY_ANALYTICS["content_filter_blocks_total"] += 1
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
        rag_context, retrieved_sources = retrieve_medical_knowledge(db, clean_text, limit=3)
        sources = sources or retrieved_sources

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
        SAFETY_ANALYTICS["emergency_flags_total"] += 1
        record_emergency_flag()
        logger.warning("Safety metric: agent_emergency_flag session_id=%s", session_id)

    return {
        "clean_message": clean_text,
        "redaction_count": redaction_count,
        **agent_result,
    }
