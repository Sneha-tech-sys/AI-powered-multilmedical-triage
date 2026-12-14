from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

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
from app.utils.dependencies import get_current_user, get_optional_user

router = APIRouter(prefix="/api/chat", tags=["AI Chat"])


@router.post("/message", response_model=ChatMessageResponse)
def send_chat_message(
    payload: ChatMessageRequest,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Process a patient symptom message with LLM triage and return specialist doctor matches."""
    try:
        effective_user_id = current_user.id if current_user else payload.user_id

        session: ChatSession | None = None
        if payload.session_id:
            session = db.query(ChatSession).filter(ChatSession.id == payload.session_id).first()
            if session and effective_user_id and session.user_id is None:
                session.user_id = effective_user_id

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
            .order_by(ChatMessage.created_at.asc())
            .all()
        )
        history = [{"role": msg.role, "content": msg.content} for msg in previous_messages[-6:]]

        raw_text = payload.message.strip()

        pipeline_result = run_chat_pipeline(
            db=db,
            session_id=session.id,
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
            session_id=session.id,
            user_id=effective_user_id,
            role="user",
            content=clean_user_text,
            language=detected_language,
        )
        db.add(user_msg)
        db.flush()

        session.language = detected_language

        assistant_msg = ChatMessage(
            session_id=session.id,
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
            session_id=session.id,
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
        raise HTTPException(status_code=500, detail=f"Chat processing failed: {exc}") from exc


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
        raise HTTPException(status_code=500, detail=f"Failed to fetch chat history: {exc}") from exc


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
def get_chat_session(
    session_id: int,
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
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found.")

        if session.user_id is not None:
            if not current_user or session.user_id != current_user.id:
                raise HTTPException(status_code=403, detail="Access denied to this chat session.")

        return ChatSessionDetail(
            id=session.id,
            language=session.language,
            created_at=session.created_at,
            messages=[ChatMessageItem.model_validate(m) for m in session.messages],
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch chat session: {exc}") from exc


@router.get("/safety-metrics")
def chat_safety_metrics():
    """Return safety guardrail analytics counters (PII redactions, emergency flags, blocks)."""
    return get_safety_analytics()
