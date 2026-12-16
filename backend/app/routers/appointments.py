from datetime import datetime, timedelta
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from zoneinfo import ZoneInfo

from app.config import get_settings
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
from app.services.email_service import build_appointment_email, send_appointment_email
from app.utils.dependencies import get_current_user
from app.utils.errors import server_error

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


def _lock_appointment(db: Session, appointment_id: int) -> None:
    """SELECT ... FOR UPDATE on the appointment row, then reload it with the locked values."""
    db.query(Appointment).filter(Appointment.id == appointment_id).with_for_update().populate_existing().one()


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
        raise server_error("Failed to load appointments.", exc) from exc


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
        raise server_error("Failed to fetch appointment.", exc) from exc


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
    background_tasks: BackgroundTasks,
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
        # Serialise concurrent cancel/reschedule/doctor actions on this appointment.
        _lock_appointment(db, appointment.id)
        if appointment.status == "cancelled":
            raise HTTPException(status_code=400, detail="Appointment is already cancelled.")
        if appointment.status == "completed":
            raise HTTPException(status_code=400, detail="Completed appointments cannot be cancelled.")

        clinic_tz = ZoneInfo(get_settings().CLINIC_TIMEZONE)
        scheduled_dt = _parse_slot_datetime(appointment.appointment_date, appointment.slot_time).replace(tzinfo=clinic_tz)
        now = datetime.now(clinic_tz)  # slot times are clinic-local; the server clock may be UTC
        if scheduled_dt <= now:
            raise HTTPException(status_code=400, detail="This appointment time has already passed.")
        # Within 24 hours the patient can still cancel (no refund), so the slot goes back to other
        # patients. Blocking it only turned "I can't come" into a no-show and an empty slot.
        late_cancel = scheduled_dt - now < timedelta(hours=24)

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
        background_tasks.add_task(
            send_appointment_email,
            build_appointment_email(db, appointment, "cancelled", cancelled_by="patient", late_cancel=late_cancel),
        )
        return _serialize_appointment(appointment)
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise server_error("Cancellation failed.", exc) from exc


@router.patch("/{appointment_id}/reschedule", response_model=AppointmentResponse)
def reschedule_appointment(
    appointment_id: int,
    payload: AppointmentReschedule,
    background_tasks: BackgroundTasks,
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
        _lock_appointment(db, appointment.id)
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
        background_tasks.add_task(
            send_appointment_email, build_appointment_email(db, appointment, "rescheduled")
        )
        return _serialize_appointment(appointment)
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Selected slot is already taken.")
    except Exception as exc:
        db.rollback()
        raise server_error("Reschedule failed.", exc) from exc
