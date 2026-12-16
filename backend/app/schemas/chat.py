from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ChatMessageRequest(BaseModel):
    """Incoming chat message payload."""

    message: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="Auto", max_length=40)
    session_id: int | None = None
    # Required to continue a guest (logged-out) session; returned by the previous reply.
    session_token: str | None = Field(default=None, max_length=64)


class ChatDoctorSuggestion(BaseModel):
    """Compact doctor profile returned alongside triage suggestions."""

    id: int
    name: str
    specialty: str
    experience: int
    fee: int
    photo: str
    rating: float
    hospital: str

    model_config = ConfigDict(from_attributes=True)


class ChatSourceItem(BaseModel):
    """Retrieved medical knowledge citation snippet."""

    source: str
    snippet: str


class ChatMessageResponse(BaseModel):
    """Structured triage response returned to the chat client."""

    session_id: int
    session_token: str
    message_id: int
    reply: str
    language: str
    suggested_specialties: list[str]
    urgency: Literal["low", "medium", "high"]
    suggested_doctors: list[ChatDoctorSuggestion]
    sources: list[ChatSourceItem] = Field(default_factory=list)
    created_at: datetime


class ChatMessageItem(BaseModel):
    """Stored message in a chat session."""

    id: int
    role: str
    content: str
    language: str
    suggested_specialties: list[str] | None = None
    urgency: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatSessionSummary(BaseModel):
    """Summary of a user's past chat conversation for Dashboard."""

    id: int
    language: str
    created_at: datetime
    message_count: int
    last_message: str

    model_config = ConfigDict(from_attributes=True)


class ChatSessionDetail(BaseModel):
    """Full conversation history for a session."""

    id: int
    language: str
    created_at: datetime
    messages: list[ChatMessageItem]

    model_config = ConfigDict(from_attributes=True)
