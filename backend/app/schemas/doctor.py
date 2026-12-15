from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field


class DoctorReview(BaseModel):
    """Patient review displayed on DoctorProfile."""

    patient_name: str
    rating: float
    comment: str
    date: str


class DoctorResponse(BaseModel):
    """Full doctor profile representation."""

    id: int
    name: str
    specialty: str
    qualification: str
    experience_years: int
    bio: str
    photo_url: str
    fee: int
    hospital: str
    city: str | None = None
    address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    languages: list[str]
    rating: float
    available_days: list[str]
    reviews: list[DoctorReview] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DoctorListResponse(BaseModel):
    """Paginated doctor listing response."""

    items: list[DoctorResponse]
    total: int
    page: int
    limit: int
    total_pages: int


class AppointmentSlotResponse(BaseModel):
    """Bookable slot entry for a given date."""

    id: int
    doctor_id: int
    date: date
    start_time: str
    end_time: str
    is_booked: bool

    model_config = ConfigDict(from_attributes=True)


class DoctorSearchRequest(BaseModel):
    """Natural-language semantic doctor search request."""

    query: str = Field(..., min_length=1, max_length=1000)
    limit: int = Field(default=10, ge=1, le=50)


class DoctorSearchResultItem(DoctorResponse):
    """Doctor response enriched with hybrid match explanation."""

    why_matched: str = ""
    score: float = 0.0


class DoctorSearchResponse(BaseModel):
    """Hybrid semantic + BM25 doctor search response."""

    items: list[DoctorSearchResultItem]
    total: int
    query: str
