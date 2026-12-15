from datetime import date, timedelta
import math
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.doctor import AppointmentSlot, Doctor
from app.schemas.doctor import (
    AppointmentSlotResponse,
    DoctorListResponse,
    DoctorResponse,
    DoctorSearchRequest,
    DoctorSearchResponse,
    DoctorSearchResultItem,
)
from app.services.doctor_match_service import CANONICAL_SPECIALTIES
from app.services.doctor_search_service import semantic_doctor_search
from app.services.nearby_service import fetch_osm_places, haversine_km, rank_places_for_specialty

router = APIRouter(prefix="/api/doctors", tags=["Doctors"])


@router.get("/specialties", response_model=list[str])
def list_specialties():
    """Return all supported medical specialties."""
    return CANONICAL_SPECIALTIES


@router.get("/nearby")
def nearby_care(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    specialty: str | None = Query(default=None),
    radius_km: float = Query(default=5, ge=1, le=25),
    db: Session = Depends(get_db),
):
    """Verified platform doctors (bookable, nearest first) plus real nearby clinics from OpenStreetMap."""
    if specialty and specialty not in CANONICAL_SPECIALTIES:
        raise HTTPException(status_code=422, detail="Unknown specialty.")

    query = db.query(Doctor)
    if specialty:
        query = query.filter(Doctor.specialty == specialty)
    verified = []
    for doc in query.all():
        distance = (
            haversine_km(lat, lng, doc.latitude, doc.longitude)
            if doc.latitude is not None and doc.longitude is not None
            else None
        )
        verified.append({**DoctorResponse.model_validate(doc).model_dump(exclude={"reviews"}), "distance_km": distance})
    verified.sort(key=lambda d: (d["distance_km"] is None, d["distance_km"] or 0, -d["rating"]))

    # Only a ~100 m-rounded position leaves our server; distances use the exact one.
    places = fetch_osm_places(round(lat, 3), round(lng, 3), radius_km)
    for place in places:
        place["distance_km"] = haversine_km(lat, lng, place["latitude"], place["longitude"])
    places = rank_places_for_specialty(places, specialty)
    return {
        "verified_doctors": verified[:6],
        "nearby_places": places[:20],
        "radius_km": radius_km,
        "attribution": "Clinic data © OpenStreetMap contributors (ODbL)",
    }


@router.post("/search", response_model=DoctorSearchResponse)
def search_doctors_semantic(
    payload: DoctorSearchRequest,
    db: Session = Depends(get_db),
):
    """Natural-language hybrid vector + BM25 doctor search with RRF re-ranking."""
    try:
        matches = semantic_doctor_search(db, query=payload.query, limit=payload.limit)
        items: list[DoctorSearchResultItem] = []
        for m in matches:
            doc = m["doctor"]
            base = DoctorResponse.model_validate(doc).model_dump()
            items.append(
                DoctorSearchResultItem(
                    **base,
                    why_matched=m["why_matched"],
                    score=m["score"],
                )
            )
        return DoctorSearchResponse(items=items, total=len(items), query=payload.query)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Doctor semantic search failed: {exc}") from exc


@router.get("", response_model=DoctorListResponse)
def list_doctors(
    specialty: str | None = Query(default=None),
    language: str | None = Query(default=None),
    min_fee: int | None = Query(default=None, ge=0),
    max_fee: int | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    availability: str | None = Query(default=None, description="Day abbreviation e.g. Mon, Tue"),
    search: str | None = Query(default=None),
    featured: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=9, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """List doctors with filtering, search, and pagination."""
    try:
        query = db.query(Doctor)

        if specialty and specialty.lower() != "all":
            query = query.filter(Doctor.specialty.ilike(specialty.strip()))
        if min_fee is not None:
            query = query.filter(Doctor.fee >= min_fee)
        if max_fee is not None:
            query = query.filter(Doctor.fee <= max_fee)
        if min_rating is not None:
            query = query.filter(Doctor.rating >= min_rating)
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Doctor.name.ilike(term),
                    Doctor.specialty.ilike(term),
                    Doctor.hospital.ilike(term),
                    Doctor.qualification.ilike(term),
                    Doctor.bio.ilike(term),
                )
            )

        doctors = query.order_by(desc(Doctor.rating), desc(Doctor.experience_years)).all()

        # Filter JSON array columns reliably across database configurations
        if language and language.lower() != "all":
            lang_lower = language.strip().lower()
            doctors = [
                d for d in doctors if any(lang_lower == item.lower() for item in (d.languages or []))
            ]

        if availability and availability.lower() != "all":
            day_lower = availability.strip().lower()[:3]
            doctors = [
                d for d in doctors if any(day_lower == item.lower()[:3] for item in (d.available_days or []))
            ]

        if featured:
            doctors = doctors[:4]
            return DoctorListResponse(
                items=[DoctorResponse.model_validate(d) for d in doctors],
                total=len(doctors),
                page=1,
                limit=4,
                total_pages=1,
            )

        total = len(doctors)
        total_pages = max(1, math.ceil(total / limit))
        offset = (page - 1) * limit
        paginated = doctors[offset : offset + limit]

        return DoctorListResponse(
            items=[DoctorResponse.model_validate(d) for d in paginated],
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch doctors: {exc}") from exc


@router.get("/{doctor_id}", response_model=DoctorResponse)
def get_doctor(doctor_id: int, db: Session = Depends(get_db)):
    """Get complete profile details for a single doctor."""
    try:
        doctor = db.query(Doctor).filter(Doctor.id == doctor_id).first()
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found.")
        return doctor
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch doctor profile: {exc}") from exc


@router.get("/{doctor_id}/slots", response_model=list[AppointmentSlotResponse])
def get_doctor_slots(
    doctor_id: int,
    slot_date: date | None = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
):
    """Get appointment slots for a doctor on a given date (or next 14 days)."""
    try:
        doctor = db.query(Doctor).filter(Doctor.id == doctor_id).first()
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found.")

        query = db.query(AppointmentSlot).filter(AppointmentSlot.doctor_id == doctor_id)
        if slot_date:
            query = query.filter(AppointmentSlot.date == slot_date)
        else:
            today = date.today()
            end_date = today + timedelta(days=14)
            query = query.filter(
                AppointmentSlot.date >= today,
                AppointmentSlot.date <= end_date,
            )

        return query.order_by(AppointmentSlot.date.asc(), AppointmentSlot.start_time.asc()).all()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch slots: {exc}") from exc
