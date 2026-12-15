import hashlib
import hmac
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
import httpx
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models.appointment import Appointment
from app.models.payment import Payment
from app.models.user import User
from app.schemas.payment import PaymentCreate, PaymentResponse, PaymentVerify
from app.utils.dependencies import get_current_user

router = APIRouter(prefix="/api/payments", tags=["Payments"])
settings = get_settings()


def razorpay_enabled() -> bool:
    """Real Razorpay checkout is used only when both keys are configured."""
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


@router.get("/config")
def payment_config():
    """Tell the frontend whether to open Razorpay Checkout or the demo flow (key id is public)."""
    if razorpay_enabled():
        return {"mode": "razorpay", "key_id": settings.RAZORPAY_KEY_ID}
    return {"mode": "sandbox", "key_id": None}


def _serialize_payment(
    payment: Payment,
    razorpay_order_id: str | None = None,
    razorpay_key_id: str | None = None,
) -> PaymentResponse:
    appt = payment.appointment
    doctor = appt.doctor if appt else None
    order_id = razorpay_order_id or (
        payment.transaction_id if str(payment.transaction_id).startswith("order_") else None
    )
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
        razorpay_order_id=order_id,
        razorpay_key_id=razorpay_key_id or (settings.RAZORPAY_KEY_ID or None),
        amount_paise=payment.amount * 100,
        currency="INR",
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
    """Create a Razorpay order (when configured) or sandbox payment record."""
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

        razorpay_order_id: str | None = None
        razorpay_key_id: str | None = None
        txn_id = f"pay_rzp_sbx_{uuid.uuid4().hex[:12]}"

        if razorpay_enabled():
            amount_paise = int(appointment.doctor.fee) * 100
            rzp_resp = httpx.post(
                "https://api.razorpay.com/v1/orders",
                auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
                json={
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": f"appt_{appointment.id}_{uuid.uuid4().hex[:6]}",
                    "notes": {
                        "appointment_id": str(appointment.id),
                        "doctor_name": appointment.doctor.name,
                    },
                },
                timeout=15.0,
            )
            if rzp_resp.status_code not in (200, 201):
                raise HTTPException(
                    status_code=502,
                    detail=f"Razorpay order creation failed: {rzp_resp.text}",
                )
            order_data = rzp_resp.json()
            razorpay_order_id = order_data["id"]
            razorpay_key_id = settings.RAZORPAY_KEY_ID
            txn_id = razorpay_order_id

        payment = Payment(
            appointment_id=appointment.id,
            amount=appointment.doctor.fee,
            status="pending",
            transaction_id=txn_id,
            payment_method=payload.payment_method or "razorpay",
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
        return _serialize_payment(
            loaded,
            razorpay_order_id=razorpay_order_id,
            razorpay_key_id=razorpay_key_id,
        )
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
    """Verify Razorpay HMAC-SHA256 signature (or sandbox payment) and confirm appointment."""
    try:
        query = (
            db.query(Payment)
            .join(Appointment, Payment.appointment_id == Appointment.id)
            .options(joinedload(Payment.appointment).joinedload(Appointment.doctor))
            .filter(Appointment.user_id == current_user.id)
        )

        if payload.payment_id:
            query = query.filter(Payment.id == payload.payment_id)
        elif payload.razorpay_order_id:
            query = query.filter(Payment.transaction_id == payload.razorpay_order_id)
        elif payload.transaction_id:
            query = query.filter(Payment.transaction_id == payload.transaction_id)
        elif payload.appointment_id:
            query = query.filter(Payment.appointment_id == payload.appointment_id).order_by(
                desc(Payment.created_at)
            )
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide payment_id, razorpay_order_id, transaction_id, or appointment_id.",
            )

        payment = query.first()
        if not payment:
            raise HTTPException(status_code=404, detail="Payment record not found.")

        if payment.status == "success":
            return _serialize_payment(payment)

        if razorpay_enabled():
            # Real gateway: never confirm without a valid Razorpay signature for this order.
            if not (payload.razorpay_order_id and payload.razorpay_payment_id and payload.razorpay_signature):
                raise HTTPException(status_code=400, detail="Payment not completed on Razorpay.")
            if payload.razorpay_order_id != payment.transaction_id:
                raise HTTPException(status_code=400, detail="Razorpay order does not match this payment.")
            body = f"{payload.razorpay_order_id}|{payload.razorpay_payment_id}".encode("utf-8")
            expected_sig = hmac.new(
                settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
                body,
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(expected_sig, payload.razorpay_signature):
                raise HTTPException(status_code=400, detail="Invalid Razorpay payment signature.")
            payment.transaction_id = payload.razorpay_payment_id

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
