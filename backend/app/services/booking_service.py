from contextlib import contextmanager
from datetime import date
import json
import logging
import threading
import time
from typing import Any
from fastapi import HTTPException, status
import redis
import redis_lock
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.utils.video import video_room_url
from app.config import get_settings
from app.database import SessionLocal
from app.models.appointment import Appointment
from app.models.doctor import AppointmentSlot, Doctor
from app.schemas.appointment import AppointmentDoctorSummary, AppointmentResponse
from app.services.metrics_service import record_booking
from app.utils.errors import server_error

logger = logging.getLogger(__name__)
settings = get_settings()

IDEMPOTENCY_TTL_SECONDS = 86400  # 24 hours
LOCK_TIMEOUT_SECONDS = 10
LOCK_BLOCKING_TIMEOUT_SECONDS = 3

_redis_client: redis.Redis | None = None
_redis_retry_after: float = 0.0
_redis_init_lock = threading.Lock()

# In-process fallback structures used only when Redis is unreachable locally
_local_locks_guard = threading.Lock()
_local_slot_locks: dict[str, threading.Lock] = {}
_local_idempotency_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def get_redis_client() -> redis.Redis | None:
    """Return a healthy Redis client if reachable, else None for local fallback."""
    global _redis_client, _redis_retry_after
    now = time.time()
    if _redis_client is None and now < _redis_retry_after:
        return None
    with _redis_init_lock:
        if _redis_client is not None:
            try:
                _redis_client.ping()
                return _redis_client
            except Exception:
                _redis_client = None
        if time.time() < _redis_retry_after:
            return None
        try:
            client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=False,
                socket_connect_timeout=0.15,
                socket_timeout=1.0,
            )
            client.ping()
            _redis_client = client
            return _redis_client
        except Exception as exc:
            _redis_retry_after = time.time() + 10.0
            logger.debug("Redis unavailable (%s); using local lock/idempotency fallback.", exc)
            return None


@contextmanager
def _acquire_slot_lock(lock_key: str):
    """Acquire distributed Redis lock (timeout=10s, blocking_timeout=3s) or local fallback lock."""
    client = get_redis_client()
    if client is not None:
        lock = redis_lock.Lock(
            client,
            name=lock_key,
            expire=LOCK_TIMEOUT_SECONDS,
            auto_renewal=False,
        )
        acquired = lock.acquire(blocking=True, timeout=LOCK_BLOCKING_TIMEOUT_SECONDS)
        if not acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slot is being booked, try again",
            )
        try:
            yield
        finally:
            try:
                lock.release()
            except Exception:
                pass
        return

    with _local_locks_guard:
        local_lock = _local_slot_locks.setdefault(lock_key, threading.Lock())
    acquired = local_lock.acquire(timeout=LOCK_BLOCKING_TIMEOUT_SECONDS)
    if not acquired:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot is being booked, try again",
        )
    try:
        yield
    finally:
        local_lock.release()


def _get_cached_idempotency(cache_key: str) -> dict[str, Any] | None:
    client = get_redis_client()
    if client is not None:
        try:
            raw = client.get(cache_key)
            if raw:
                return json.loads(raw.decode("utf-8"))
        except Exception as exc:
            logger.debug("Redis idempotency read failed: %s", exc)
    with _local_locks_guard:
        entry = _local_idempotency_cache.get(cache_key)
        if entry and entry[0] > time.time():
            return entry[1]
        if entry:
            _local_idempotency_cache.pop(cache_key, None)
    return None


def _store_cached_idempotency(cache_key: str, payload: dict[str, Any]) -> None:
    client = get_redis_client()
    if client is not None:
        try:
            client.setex(cache_key, IDEMPOTENCY_TTL_SECONDS, json.dumps(payload, default=str))
            return
        except Exception as exc:
            logger.debug("Redis idempotency write failed: %s", exc)
    with _local_locks_guard:
        _local_idempotency_cache[cache_key] = (
            time.time() + IDEMPOTENCY_TTL_SECONDS,
            payload,
        )


def serialize_appointment(appointment: Appointment) -> AppointmentResponse:
    """Serialize Appointment ORM model into AppointmentResponse."""
    latest_payment = (
        sorted(appointment.payments, key=lambda p: p.created_at, reverse=True)[0]
        if appointment.payments
        else None
    )
    doctor_summary = (
        AppointmentDoctorSummary.model_validate(appointment.doctor)
        if appointment.doctor
        else None
    )
    return AppointmentResponse(
        id=appointment.id,
        user_id=appointment.user_id,
        doctor_id=appointment.doctor_id,
        appointment_date=appointment.appointment_date,
        slot_time=appointment.slot_time,
        status=appointment.status,
        reason=appointment.reason,
        patient_age=appointment.patient_age,
        patient_gender=appointment.patient_gender,
        notes=appointment.notes,
        created_at=appointment.created_at,
        doctor=doctor_summary,
        payment_status=latest_payment.status if latest_payment else "unpaid",
        fee=appointment.doctor.fee if appointment.doctor else 0,
        video_room_url=(
            video_room_url(appointment.id)
            if appointment.status not in ("cancelled", "completed")
            else None
        ),
    )


def book_slot(
    db: Session | None,
    user_id: int,
    doctor_id: int,
    appointment_date: date,
    slot_time: str,
    reason: str = "Consultation",
    patient_age: int = 30,
    patient_gender: str = "Other",
    notes: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Book a doctor slot safely with Redis distributed lock, SERIALIZABLE tx, and idempotency."""
    clean_idem = (idempotency_key or "").strip()
    cache_key = f"idempotency:appointment:{user_id}:{clean_idem}" if clean_idem else ""
    if cache_key:
        cached = _get_cached_idempotency(cache_key)
        if cached is not None:
            return cached

    lock_key = f"lock:slot:{doctor_id}:{appointment_date.isoformat()}:{slot_time}"
    with _acquire_slot_lock(lock_key):
        if cache_key:
            cached = _get_cached_idempotency(cache_key)
            if cached is not None:
                return cached

        own_session = db is None
        session = SessionLocal() if own_session else db
        try:
            if session.in_transaction():
                session.rollback()
            session.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))

            doctor = session.query(Doctor).filter(Doctor.id == doctor_id).first()
            if not doctor:
                session.rollback()
                raise HTTPException(status_code=404, detail="Doctor not found.")

            slot = (
                session.query(AppointmentSlot)
                .filter(
                    AppointmentSlot.doctor_id == doctor_id,
                    AppointmentSlot.date == appointment_date,
                    AppointmentSlot.start_time == slot_time,
                )
                .with_for_update()
                .first()
            )
            if not slot:
                session.rollback()
                raise HTTPException(status_code=404, detail="Selected slot is not available.")
            if slot.is_booked:
                session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This time slot is already booked.",
                )

            existing_appt = (
                session.query(Appointment)
                .filter(
                    Appointment.doctor_id == doctor_id,
                    Appointment.appointment_date == appointment_date,
                    Appointment.slot_time == slot_time,
                    # A cancelled appointment frees its slot; only active bookings block it.
                    Appointment.status != "cancelled",
                )
                .first()
            )
            if existing_appt:
                session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This time slot is already booked.",
                )

            appointment = Appointment(
                user_id=user_id,
                doctor_id=doctor_id,
                appointment_date=appointment_date,
                slot_time=slot_time,
                status="pending",
                reason=reason.strip(),
                patient_age=patient_age,
                patient_gender=patient_gender.strip(),
                notes=notes.strip() if notes else None,
            )
            slot.is_booked = True
            session.add(appointment)
            session.commit()
            session.refresh(appointment)

            loaded = (
                session.query(Appointment)
                .options(joinedload(Appointment.doctor), joinedload(Appointment.payments))
                .filter(Appointment.id == appointment.id)
                .first()
            )
            response_dict = serialize_appointment(loaded).model_dump(mode="json")
            record_booking("created")
            if cache_key:
                _store_cached_idempotency(cache_key, response_dict)
            return response_dict

        except HTTPException as exc:
            if db_or_session := locals().get("session"):
                if db_or_session.in_transaction():
                    db_or_session.rollback()
            if exc.status_code == status.HTTP_409_CONFLICT:
                record_booking("conflict")
            else:
                record_booking("error")
            raise
        except (IntegrityError, DBAPIError):
            if session.in_transaction():
                session.rollback()
            record_booking("conflict")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This time slot has just been booked by another patient.",
            )
        except Exception as exc:
            if session.in_transaction():
                session.rollback()
            record_booking("error")
            raise server_error("Booking failed.", exc) from exc
        finally:
            if own_session:
                session.close()
