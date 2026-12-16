import hashlib
import hmac
import threading

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.schemas.chat import (
    ChatDoctorSuggestion,
    ChatMessageItem,
    ChatMessageRequest,
    ChatMessageResponse,
    ChatSessionDetail,
    ChatSessionSummary,
    ChatSourceItem,
)
from app.services.chat_pipeline import get_safety_analytics, run_chat_pipeline
from app.services.metrics_service import set_active_chat_sessions
from app.utils.dependencies import get_current_user, get_optional_user, require_role
from app.utils.errors import server_error
from app.utils.rate_limit import check_rate_limit, client_ip

router = APIRouter(prefix="/api/chat", tags=["AI Chat"])
settings = get_settings()

# Caps simultaneous LLM conversations per worker. Each one holds a worker thread for up to a minute;
# without a cap a burst of chats would take every thread and stall login, booking and payments too.
_chat_slots = threading.BoundedSemaphore(max(1, settings.MAX_CONCURRENT_CHATS))


def session_token(session_id: int) -> str:
    """Unguessable proof of access to a guest chat session (guest sessions have no owner to check)."""
    key = settings.JWT_SECRET_KEY.encode("utf-8")
    return hmac.new(key, f"chat-session:{session_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:40]


def _valid_token(session_id: int, token: str | None) -> bool:
    return bool(token) and hmac.compare_digest(session_token(session_id), token)


def _can_use_session(session: ChatSession, user: User | None, token: str | None) -> bool:
    if session.user_id is not None:
        return user is not None and session.user_id == user.id
    return _valid_token(session.id, token)


def _chat_rate_limit(request: Request, user: User | None) -> None:
    identity = f"user:{user.id}" if user else f"ip:{client_ip(request)}"
    check_rate_limit("chat-minute", identity, limit=20, window_seconds=60)
    check_rate_limit("chat-day", identity, limit=300, window_seconds=86400)


@router.post("/message", response_model=ChatMessageResponse)
def send_chat_message(
    payload: ChatMessageRequest,
    request: Request,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Process a patient symptom message with LLM triage and return specialist doctor matches."""
    _chat_rate_limit(request, current_user)
    if not _chat_slots.acquire(timeout=15):
        raise HTTPException(
            status_code=503,
            detail="The assistant is busy right now. Please try again in a few seconds.",
            headers={"Retry-After": "5"},
        )
    try:
        # Identity comes only from the auth token. A user_id in the request body is ignored:
        # trusting it let anyone write into another patient's chat history.
        effective_user_id = current_user.id if current_user else None

        session: ChatSession | None = None
        if payload.session_id:
            found = db.query(ChatSession).filter(ChatSession.id == payload.session_id).first()
            # Someone else's session (or a guess) silently starts a new conversation instead, so their
            # messages are never read into this conversation's history.
            if found and _can_use_session(found, current_user, payload.session_token):
                session = found
                if effective_user_id and session.user_id is None:
                    session.user_id = effective_user_id  # a guest who logs in keeps the conversation

        if not session:
            session = ChatSession(user_id=effective_user_id, language=payload.language)
            db.add(session)
            db.flush()
        else:
            session.language = payload.language

        # Build recent history for multi-turn conversational context
        previous_messages = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            # id breaks ties: a user message and its reply are saved in one transaction with the same now().
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(6)
            .all()
        )
        history = [{"role": msg.role, "content": msg.content} for msg in reversed(previous_messages)]
        session_id = session.id

        raw_text = payload.message.strip()

        pipeline_result = run_chat_pipeline(
            db=db,
            session_id=session_id,
            raw_message=raw_text,
            language=payload.language,
            history=history,
        )

        detected_language = pipeline_result["language"]
        clean_user_text = pipeline_result["clean_message"]
        reply_text = pipeline_result["reply"]
        suggested_specialties = pipeline_result["suggested_specialties"]
        urgency = pipeline_result["urgency"]
        doctors = pipeline_result["suggested_doctors"]
        sources = [
            ChatSourceItem(source=s["source"], snippet=s["snippet"])
            for s in pipeline_result.get("sources", [])
        ]

        user_msg = ChatMessage(
            session_id=session_id,
            user_id=effective_user_id,
            role="user",
            content=clean_user_text,
            language=detected_language,
        )
        db.add(user_msg)
        db.flush()

        session.language = detected_language

        assistant_msg = ChatMessage(
            session_id=session_id,
            user_id=effective_user_id,
            role="assistant",
            content=reply_text,
            language=detected_language,
            suggested_specialties=suggested_specialties,
            urgency=urgency,
        )
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)
        set_active_chat_sessions(db.query(ChatSession).count())

        suggested_doctors = [
            ChatDoctorSuggestion(
                id=doc["id"] if isinstance(doc, dict) else doc.id,
                name=doc["name"] if isinstance(doc, dict) else doc.name,
                specialty=doc["specialty"] if isinstance(doc, dict) else doc.specialty,
                experience=doc["experience_years"] if isinstance(doc, dict) else doc.experience_years,
                fee=doc["fee"] if isinstance(doc, dict) else doc.fee,
                photo=doc["photo_url"] if isinstance(doc, dict) else doc.photo_url,
                rating=doc["rating"] if isinstance(doc, dict) else doc.rating,
                hospital=doc["hospital"] if isinstance(doc, dict) else doc.hospital,
            )
            for doc in doctors
        ]

        return ChatMessageResponse(
            session_id=session_id,
            session_token=session_token(session_id),
            message_id=assistant_msg.id,
            reply=reply_text,
            language=detected_language,
            suggested_specialties=suggested_specialties,
            urgency=urgency,
            suggested_doctors=suggested_doctors,
            sources=sources,
            created_at=assistant_msg.created_at,
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise server_error("Chat processing failed.", exc) from exc
    finally:
        _chat_slots.release()


@router.get("/sessions", response_model=list[ChatSessionSummary])
def list_user_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List past chat conversations for the authenticated user."""
    try:
        sessions = (
            db.query(ChatSession)
            .options(joinedload(ChatSession.messages))
            .filter(ChatSession.user_id == current_user.id)
            .order_by(desc(ChatSession.created_at))
            .all()
        )
        summaries: list[ChatSessionSummary] = []
        for s in sessions:
            if not s.messages:
                continue
            first_user_msg = next((m.content for m in s.messages if m.role == "user"), s.messages[-1].content)
            summaries.append(
                ChatSessionSummary(
                    id=s.id,
                    language=s.language,
                    created_at=s.created_at,
                    message_count=len(s.messages),
                    last_message=first_user_msg[:120],
                )
            )
        return summaries
    except Exception as exc:
        raise server_error("Failed to fetch chat history.", exc) from exc


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
def get_chat_session(
    session_id: int,
    token: str | None = Query(default=None, max_length=64),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Retrieve all messages in a chat session."""
    try:
        session = (
            db.query(ChatSession)
            .options(joinedload(ChatSession.messages))
            .filter(ChatSession.id == session_id)
            .first()
        )
        # Same 404 for "missing" and "not yours", so session ids cannot be probed.
        if not session or not _can_use_session(session, current_user, token):
            raise HTTPException(status_code=404, detail="Chat session not found.")

        return ChatSessionDetail(
            id=session.id,
            language=session.language,
            created_at=session.created_at,
            messages=[ChatMessageItem.model_validate(m) for m in session.messages],
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise server_error("Failed to fetch chat session.", exc) from exc


@router.get("/safety-metrics")
def chat_safety_metrics(_admin: User = Depends(require_role("admin"))):
    """Return safety guardrail analytics counters (PII redactions, emergency flags, blocks)."""
    return get_safety_analytics()
