from datetime import date, timedelta
import math
from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.appointment import Appointment
from app.models.chat import ChatSession
from app.models.doctor import Doctor
from app.models.payment import Payment
from app.models.user import User
from app.utils.dependencies import require_role

router = APIRouter(prefix="/api/admin", tags=["Admin Analytics"])


@router.get("/stats")
def get_admin_stats(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Return high-level hospital KPIs and chart series for the Admin Dashboard."""
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_bookings = db.query(func.count(Appointment.id)).scalar() or 0
    total_ai_chats = db.query(func.count(ChatSession.id)).scalar() or 0

    paid_revenue = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.status == "paid")
        .scalar()
        or 0
    )
    if paid_revenue == 0:
        confirmed_fees = (
            db.query(func.coalesce(func.sum(Doctor.fee), 0))
            .join(Appointment, Appointment.doctor_id == Doctor.id)
            .filter(Appointment.status.in_(["confirmed", "completed"]))
            .scalar()
            or 0
        )
        total_revenue = int(confirmed_fees)
    else:
        total_revenue = int(paid_revenue)

    # Chats by language
    lang_rows = (
        db.query(ChatSession.language, func.count(ChatSession.id))
        .group_by(ChatSession.language)
        .all()
    )
    chats_by_language = {lang or "Unknown": int(cnt) for lang, cnt in lang_rows}

    # Bookings by specialty
    spec_rows = (
        db.query(Doctor.specialty, func.count(Appointment.id))
        .join(Appointment, Appointment.doctor_id == Doctor.id)
        .group_by(Doctor.specialty)
        .all()
    )
    bookings_by_specialty = {spec: int(cnt) for spec, cnt in spec_rows}

    # Bookings over last 30 days
    start_day = date.today() - timedelta(days=29)
    day_rows = (
        db.query(Appointment.appointment_date, func.count(Appointment.id))
        .filter(Appointment.appointment_date >= start_day)
        .group_by(Appointment.appointment_date)
        .order_by(Appointment.appointment_date.asc())
        .all()
    )
    counts_by_day = {d.isoformat(): int(c) for d, c in day_rows if d}
    bookings_last_30_days = []
    for offset in range(30):
        d = (start_day + timedelta(days=offset)).isoformat()
        bookings_last_30_days.append({"date": d, "bookings": counts_by_day.get(d, 0)})

    return {
        "total_users": int(total_users),
        "total_bookings": int(total_bookings),
        "total_revenue": total_revenue,
        "total_ai_chats": int(total_ai_chats),
        "chats_by_language": chats_by_language,
        "bookings_by_specialty": bookings_by_specialty,
        "bookings_last_30_days": bookings_last_30_days,
    }


@router.get("/users")
def list_admin_users(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """List paginated users for the Admin Dashboard."""
    total = db.query(func.count(User.id)).scalar() or 0
    total_pages = max(1, math.ceil(total / limit))
    offset = (page - 1) * limit
    users = (
        db.query(User)
        .order_by(desc(User.created_at), desc(User.id))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "role": u.role,
                "doctor_id": u.doctor_id,
                "created_at": u.created_at,
            }
            for u in users
        ],
        "total": int(total),
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.get("/bookings")
def list_admin_bookings(
    status: str | None = Query(default=None),
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """List all appointments with optional status filter."""
    query = (
        db.query(Appointment)
        .options(joinedload(Appointment.user), joinedload(Appointment.doctor))
        .order_by(desc(Appointment.created_at), desc(Appointment.id))
    )
    if status and status.lower() != "all":
        query = query.filter(Appointment.status == status.strip().lower())

    bookings = query.limit(200).all()
    return {
        "items": [
            {
                "id": b.id,
                "patient_name": b.user.full_name if b.user else "Unknown",
                "patient_email": b.user.email if b.user else "",
                "doctor_name": b.doctor.name if b.doctor else "Unknown",
                "specialty": b.doctor.specialty if b.doctor else "",
                "fee": b.doctor.fee if b.doctor else 0,
                "appointment_date": b.appointment_date,
                "slot_time": b.slot_time,
                "status": b.status,
                "reason": b.reason,
                "created_at": b.created_at,
            }
            for b in bookings
        ],
        "total": len(bookings),
    }
