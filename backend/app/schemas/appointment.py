from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field


class AppointmentCreate(BaseModel):
    """Create appointment payload."""

    doctor_id: int = Field(..., gt=0)
    appointment_date: date
    slot_time: str = Field(..., min_length=4, max_length=20)
    reason: str = Field(..., min_length=3, max_length=255)
    patient_age: int = Field(..., ge=0, le=120)
    patient_gender: str = Field(..., min_length=1, max_length=20)
    notes: str | None = Field(default=None, max_length=1000)


class AppointmentReschedule(BaseModel):
    """Reschedule an existing appointment to a new date and slot."""

    appointment_date: date
    slot_time: str = Field(..., min_length=4, max_length=20)


class AppointmentDoctorSummary(BaseModel):
    """Compact doctor details embedded in appointment records."""

    id: int
    name: str
    specialty: str
    hospital: str
    fee: int
    photo_url: str

    model_config = ConfigDict(from_attributes=True)


class AppointmentResponse(BaseModel):
    """Appointment response with doctor and payment status."""

    id: int
    user_id: int
    doctor_id: int
    appointment_date: date
    slot_time: str
    status: str
    reason: str
    patient_age: int
    patient_gender: str
    notes: str | None = None
    created_at: datetime
    doctor: AppointmentDoctorSummary | None = None
    payment_status: str = "unpaid"
    fee: int = 0
    video_room_url: str | None = None

    model_config = ConfigDict(from_attributes=True)
