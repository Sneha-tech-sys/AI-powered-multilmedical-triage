from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.appointment import Appointment
from app.models.doctor import AppointmentSlot, Doctor
from app.models.user import User
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentReschedule,
    AppointmentResponse,
)
from app.services.booking_service import book_slot, serialize_appointment
from app.utils.dependencies import get_current_user

router = APIRouter(prefix="/api/appointments", tags=["Appointments"])

_serialize_appointment = serialize_appointment


def _parse_slot_datetime(appointment_date, slot_time: str) -> datetime:
    hour, minute = (int(part) for part in slot_time.split(":")[:2])
    return datetime(
        appointment_date.year,
        appointment_date.month,
        appointment_date.day,
        hour,
        minute,
    )


@router.get("", response_model=list[AppointmentResponse])
def list_my_appointments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all appointments for the authenticated user."""
    try:
        appointments = (
            db.query(Appointment)
            .options(joinedload(Appointment.doctor), joinedload(Appointment.payments))
            .filter(Appointment.user_id == current_user.id)
            .order_by(desc(Appointment.appointment_date), desc(Appointment.created_at))
            .all()
        )
        return [_serialize_appointment(a) for a in appointments]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load appointments: {exc}") from exc


@router.get("/{appointment_id}", response_model=AppointmentResponse)
def get_appointment(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get details for a single appointment owned by the user."""
    try:
        appointment = (
            db.query(Appointment)
            .options(joinedload(Appointment.doctor), joinedload(Appointment.payments))
            .filter(Appointment.id == appointment_id, Appointment.user_id == current_user.id)
            .first()
        )
        if not appointment:
            raise HTTPException(status_code=404, detail="Appointment not found.")
        return _serialize_appointment(appointment)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch appointment: {exc}") from exc


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreate,
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Book an appointment slot safely using Redis distributed lock + SERIALIZABLE isolation."""
    user_id = current_user.id
    # Release auth dependency DB connection before waiting on distributed slot lock
    db.close()
    return book_slot(
        db=None,
        user_id=user_id,
        doctor_id=payload.doctor_id,
        appointment_date=payload.appointment_date,
        slot_time=payload.slot_time,
        reason=payload.reason,
        patient_age=payload.patient_age,
        patient_gender=payload.patient_gender,
        notes=payload.notes,
        idempotency_key=x_idempotency_key,
    )


@router.patch("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_appointment(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancel an upcoming appointment (>24h before scheduled time) and release its slot."""
    try:
        appointment = (
            db.query(Appointment)
            .options(joinedload(Appointment.doctor), joinedload(Appointment.payments))
            .filter(Appointment.id == appointment_id, Appointment.user_id == current_user.id)
            .first()
        )
        if not appointment:
            raise HTTPException(status_code=404, detail="Appointment not found.")
        if appointment.status == "cancelled":
            raise HTTPException(status_code=400, detail="Appointment is already cancelled.")
        if appointment.status == "completed":
            raise HTTPException(status_code=400, detail="Completed appointments cannot be cancelled.")

        scheduled_dt = _parse_slot_datetime(appointment.appointment_date, appointment.slot_time)
        if scheduled_dt - datetime.now() < timedelta(hours=24):
            raise HTTPException(
                status_code=400,
                detail="Appointments can only be cancelled more than 24 hours in advance.",
            )

        appointment.status = "cancelled"
        slot = (
            db.query(AppointmentSlot)
            .filter(
                AppointmentSlot.doctor_id == appointment.doctor_id,
                AppointmentSlot.date == appointment.appointment_date,
                AppointmentSlot.start_time == appointment.slot_time,
            )
            .first()
        )
        if slot:
            slot.is_booked = False

        db.commit()
        db.refresh(appointment)
        return _serialize_appointment(appointment)
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Cancellation failed: {exc}") from exc


@router.patch("/{appointment_id}/reschedule", response_model=AppointmentResponse)
def reschedule_appointment(
    appointment_id: int,
    payload: AppointmentReschedule,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reschedule an appointment to another available slot for the same doctor."""
    try:
        appointment = (
            db.query(Appointment)
            .options(joinedload(Appointment.doctor), joinedload(Appointment.payments))
            .filter(Appointment.id == appointment_id, Appointment.user_id == current_user.id)
            .first()
        )
        if not appointment:
            raise HTTPException(status_code=404, detail="Appointment not found.")
        if appointment.status in ("cancelled", "completed"):
            raise HTTPException(status_code=400, detail="This appointment cannot be rescheduled.")

        new_slot = (
            db.query(AppointmentSlot)
            .filter(
                AppointmentSlot.doctor_id == appointment.doctor_id,
                AppointmentSlot.date == payload.appointment_date,
                AppointmentSlot.start_time == payload.slot_time,
            )
            .with_for_update()
            .first()
        )
        if not new_slot:
            raise HTTPException(status_code=404, detail="Requested time slot not found.")
        if new_slot.is_booked:
            raise HTTPException(status_code=409, detail="Requested time slot is already booked.")

        old_slot = (
            db.query(AppointmentSlot)
            .filter(
                AppointmentSlot.doctor_id == appointment.doctor_id,
                AppointmentSlot.date == appointment.appointment_date,
                AppointmentSlot.start_time == appointment.slot_time,
            )
            .first()
        )
        if old_slot:
            old_slot.is_booked = False

        new_slot.is_booked = True
        appointment.appointment_date = payload.appointment_date
        appointment.slot_time = payload.slot_time

        db.commit()
        db.refresh(appointment)
        return _serialize_appointment(appointment)
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Selected slot is already taken.")
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Reschedule failed: {exc}") from exc
