from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.care_service import normalize_time

VitalKind = Literal["bp", "sugar", "pulse", "spo2", "weight", "temperature"]


class MedicationIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    dosage: str | None = Field(default=None, max_length=100)
    instructions: str | None = Field(default=None, max_length=255)
    times: list[str] = Field(..., min_length=1, max_length=8)
    start_date: date | None = None
    end_date: date | None = None
    active: bool = True

    @field_validator("times")
    @classmethod
    def _times(cls, value: list[str]) -> list[str]:
        out = []
        for t in value:
            norm = normalize_time(t)
            if not norm:
                raise ValueError(f"Invalid time '{t}'. Use HH:MM.")
            out.append(norm)
        return sorted(set(out))


class MedicationOut(BaseModel):
    id: int
    name: str
    dosage: str | None
    instructions: str | None
    times: list[str]
    start_date: date | None
    end_date: date | None
    active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DoseLogIn(BaseModel):
    date: date
    time: str
    status: Literal["taken", "skipped"]


class VitalIn(BaseModel):
    kind: VitalKind
    value: float = Field(..., gt=0, lt=1000)
    value2: float | None = Field(default=None, gt=0, lt=1000)
    note: str | None = Field(default=None, max_length=255)


class VitalOut(BaseModel):
    id: int
    kind: str
    value: float
    value2: float | None
    unit: str
    note: str | None
    source: str
    status: str
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VoiceTextIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)
    save: bool = True


class RecordOut(BaseModel):
    id: int
    title: str
    record_type: str
    mime_type: str
    ai_summary: str | None
    ai_data: dict | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ContactIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    relation: str = Field(..., min_length=1, max_length=50)
    phone: str = Field(..., min_length=6, max_length=30)
    email: str | None = Field(default=None, max_length=255)
    is_emergency: bool = True


class ContactOut(BaseModel):
    id: int
    name: str
    relation: str
    phone: str
    email: str | None
    is_emergency: bool
    share_token: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SOSIn(BaseModel):
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    message: str | None = Field(default=None, max_length=1000)
    trigger: Literal["button", "voice", "fall"] = "button"


class CheckInIn(BaseModel):
    mood: int = Field(..., ge=1, le=5)
    message: str | None = Field(default=None, max_length=2000)
    language: str = Field(default="Hinglish", max_length=20)


class AssistantTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=2000)


class AssistantIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="Auto", max_length=20)
    history: list[AssistantTurn] = Field(default_factory=list, max_length=20)


class SummarySendIn(BaseModel):
    language: str = Field(default="Hinglish", max_length=20)
