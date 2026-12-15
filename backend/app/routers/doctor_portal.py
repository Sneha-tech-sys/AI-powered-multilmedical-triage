from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session, joinedload

from app.utils.video import video_room_url
from app.database import get_db
from app.models.appointment import Appointment
from app.models.doctor import AppointmentSlot
from app.models.user import User
from app.utils.dependencies import require_role

router = APIRouter(prefix="/api/doctor", tags=["Doctor Portal"])

UPLOADS_DIR = Path("uploads")


class DoctorAppointmentStatusUpdate(BaseModel):
    status: str


def _ensure_doctor_id(current_user: User) -> int:
    if not current_user.doctor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor profile is not linked to this account.",
        )
    return current_user.doctor_id


@router.get("/appointments")
def list_doctor_appointments(
    current_user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """Return all appointments assigned to the logged-in doctor."""
    doctor_id = _ensure_doctor_id(current_user)
    appointments = (
        db.query(Appointment)
        .options(joinedload(Appointment.user), joinedload(Appointment.payments))
        .filter(Appointment.doctor_id == doctor_id)
        .order_by(desc(Appointment.appointment_date), asc(Appointment.slot_time))
        .all()
    )
    return [
        {
            "id": a.id,
            "doctor_id": a.doctor_id,
            "appointment_date": a.appointment_date,
            "slot_time": a.slot_time,
            "status": a.status,
            "reason": a.reason,
            "patient_age": a.patient_age,
            "patient_gender": a.patient_gender,
            "notes": a.notes,
            "prescription_text": a.prescription_text,
            "prescription_pdf_path": a.prescription_pdf_path,
            "video_room_url": (
                video_room_url(a.id) if a.status not in ("cancelled", "completed") else None
            ),
            "patient": {
                "id": a.user.id if a.user else None,
                "full_name": a.user.full_name if a.user else "Patient",
                "email": a.user.email if a.user else "",
                "phone": a.user.phone if a.user else "",
            },
            "created_at": a.created_at,
        }
        for a in appointments
    ]


@router.patch("/appointments/{appointment_id}")
def update_doctor_appointment_status(
    appointment_id: int,
    payload: DoctorAppointmentStatusUpdate,
    current_user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """Approve (confirmed), reject (cancelled), or complete an appointment."""
    doctor_id = _ensure_doctor_id(current_user)
    next_status = payload.status.strip().lower()
    if next_status not in ("confirmed", "completed", "cancelled"):
        raise HTTPException(status_code=400, detail="Invalid status. Use confirmed, completed, or cancelled.")

    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.doctor_id == doctor_id)
        .first()
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found for this doctor.")

    appt.status = next_status
    if next_status == "cancelled":
        slot = (
            db.query(AppointmentSlot)
            .filter(
                AppointmentSlot.doctor_id == doctor_id,
                AppointmentSlot.date == appt.appointment_date,
                AppointmentSlot.start_time == appt.slot_time,
            )
            .first()
        )
        if slot:
            slot.is_booked = False

    db.commit()
    db.refresh(appt)
    return {"id": appt.id, "status": appt.status}


@router.post("/appointments/{appointment_id}/prescription")
async def save_appointment_prescription(
    appointment_id: int,
    request: Request,
    prescription_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    current_user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """Save prescription text and/or upload a prescription PDF into ./uploads/."""
    doctor_id = _ensure_doctor_id(current_user)
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.doctor_id == doctor_id)
        .first()
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found for this doctor.")

    # Support JSON body as well as multipart/form-data
    text_value = prescription_text
    if text_value is None and "application/json" in (request.headers.get("content-type") or "").lower():
        body = await request.json()
        text_value = body.get("prescription_text")

    if text_value is not None:
        appt.prescription_text = text_value.strip()

    if file is not None and file.filename:
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        safe_ext = Path(file.filename).suffix.lower() or ".pdf"
        filename = f"rx_appt_{appointment_id}_{uuid.uuid4().hex[:8]}{safe_ext}"
        dest = UPLOADS_DIR / filename
        content = await file.read()
        dest.write_bytes(content)
        appt.prescription_pdf_path = str(dest).replace("\\", "/")

    if not appt.prescription_text and not appt.prescription_pdf_path:
        raise HTTPException(status_code=400, detail="Provide prescription_text or a PDF file.")

    db.commit()
    db.refresh(appt)
    return {
        "id": appt.id,
        "prescription_text": appt.prescription_text,
        "prescription_pdf_path": appt.prescription_pdf_path,
    }


@router.get("/schedule")
def get_doctor_schedule(
    current_user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """Return upcoming 14-day slot overview for the logged-in doctor."""
    doctor_id = _ensure_doctor_id(current_user)
    slots = (
        db.query(AppointmentSlot)
        .filter(AppointmentSlot.doctor_id == doctor_id)
        .order_by(asc(AppointmentSlot.date), asc(AppointmentSlot.start_time))
        .all()
    )
    return [
        {
            "id": s.id,
            "doctor_id": s.doctor_id,
            "date": s.date,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "is_booked": s.is_booked,
        }
        for s in slots
    ]


@router.patch("/slots/{slot_id}")
def toggle_doctor_slot(
    slot_id: int,
    current_user: User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """Toggle a slot's availability (is_booked) for the logged-in doctor."""
    doctor_id = _ensure_doctor_id(current_user)
    slot = (
        db.query(AppointmentSlot)
        .filter(AppointmentSlot.id == slot_id, AppointmentSlot.doctor_id == doctor_id)
        .first()
    )
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found for this doctor.")

    slot.is_booked = not slot.is_booked
    db.commit()
    db.refresh(slot)
    return {"id": slot.id, "is_booked": slot.is_booked}
