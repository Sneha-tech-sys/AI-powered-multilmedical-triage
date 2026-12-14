import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.appointment import Appointment
from app.models.payment import Payment
from app.models.user import User
from app.schemas.payment import PaymentCreate, PaymentResponse, PaymentVerify
from app.utils.dependencies import get_current_user

router = APIRouter(prefix="/api/payments", tags=["Payments"])


def _serialize_payment(payment: Payment) -> PaymentResponse:
    appt = payment.appointment
    doctor = appt.doctor if appt else None
    return PaymentResponse(
        id=payment.id,
        appointment_id=payment.appointment_id,
        amount=payment.amount,
        status=payment.status,
        transaction_id=payment.transaction_id,
        payment_method=payment.payment_method,
        created_at=payment.created_at,
        doctor_name=doctor.name if doctor else None,
        specialty=doctor.specialty if doctor else None,
        appointment_date=appt.appointment_date.isoformat() if appt else None,
    )


@router.get("", response_model=list[PaymentResponse])
def list_my_payments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return payment transaction history for the authenticated user."""
    try:
        payments = (
            db.query(Payment)
            .join(Appointment, Payment.appointment_id == Appointment.id)
            .options(joinedload(Payment.appointment).joinedload(Appointment.doctor))
            .filter(Appointment.user_id == current_user.id)
            .order_by(desc(Payment.created_at))
            .all()
        )
        return [_serialize_payment(p) for p in payments]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch payment history: {exc}") from exc


@router.post("/create", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a sandbox payment transaction record for a pending appointment."""
    try:
        appointment = (
            db.query(Appointment)
            .options(joinedload(Appointment.doctor))
            .filter(
                Appointment.id == payload.appointment_id,
                Appointment.user_id == current_user.id,
            )
            .first()
        )
        if not appointment:
            raise HTTPException(status_code=404, detail="Appointment not found.")
        if appointment.status == "cancelled":
            raise HTTPException(status_code=400, detail="Cannot pay for a cancelled appointment.")

        existing_success = (
            db.query(Payment)
            .filter(Payment.appointment_id == appointment.id, Payment.status == "success")
            .first()
        )
        if existing_success:
            return _serialize_payment(existing_success)

        txn_id = f"pay_rzp_sbx_{uuid.uuid4().hex[:12]}"
        payment = Payment(
            appointment_id=appointment.id,
            amount=appointment.doctor.fee,
            status="pending",
            transaction_id=txn_id,
            payment_method=payload.payment_method,
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

        loaded = (
            db.query(Payment)
            .options(joinedload(Payment.appointment).joinedload(Appointment.doctor))
            .filter(Payment.id == payment.id)
            .first()
        )
        return _serialize_payment(loaded)
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Payment initialization failed: {exc}") from exc


@router.post("/verify", response_model=PaymentResponse)
def verify_payment(
    payload: PaymentVerify,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify sandbox payment, mark it success, and confirm the linked appointment."""
    try:
        query = (
            db.query(Payment)
            .join(Appointment, Payment.appointment_id == Appointment.id)
            .options(joinedload(Payment.appointment).joinedload(Appointment.doctor))
            .filter(Appointment.user_id == current_user.id)
        )

        if payload.payment_id:
            query = query.filter(Payment.id == payload.payment_id)
        elif payload.transaction_id:
            query = query.filter(Payment.transaction_id == payload.transaction_id)
        elif payload.appointment_id:
            query = query.filter(Payment.appointment_id == payload.appointment_id).order_by(
                desc(Payment.created_at)
            )
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide payment_id, transaction_id, or appointment_id.",
            )

        payment = query.first()
        if not payment:
            raise HTTPException(status_code=404, detail="Payment record not found.")

        payment.status = "success"
        if payment.appointment:
            payment.appointment.status = "confirmed"

        db.commit()
        db.refresh(payment)
        return _serialize_payment(payment)
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Payment verification failed: {exc}") from exc
