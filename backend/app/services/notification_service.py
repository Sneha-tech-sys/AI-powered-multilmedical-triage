"""Caregiver alerts: always stored in-app; also sent by SMS/WhatsApp through Twilio when configured."""
import logging

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.care import CareContact, CareNotification

logger = logging.getLogger(__name__)


def _send_twilio(to_phone: str, body: str) -> str:
    """Send one message via Twilio REST; return 'sent', 'failed' or 'in_app' (not configured)."""
    s = get_settings()
    if not (s.TWILIO_ACCOUNT_SID and s.TWILIO_AUTH_TOKEN and s.TWILIO_FROM_NUMBER):
        return "in_app"
    sender = s.TWILIO_FROM_NUMBER
    to = to_phone.strip()
    if sender.startswith("whatsapp:") and not to.startswith("whatsapp:"):
        to = f"whatsapp:{to}"
    try:
        resp = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{s.TWILIO_ACCOUNT_SID}/Messages.json",
            data={"From": sender, "To": to, "Body": body[:1500]},
            auth=(s.TWILIO_ACCOUNT_SID, s.TWILIO_AUTH_TOKEN),
            timeout=10.0,
        )
        if resp.status_code < 300:
            return "sent"
        logger.warning("Twilio send failed status=%s", resp.status_code)
    except Exception as exc:
        logger.warning("Twilio send error: %s", exc)
    return "failed"


def notify_contacts(
    db: Session,
    user_id: int,
    kind: str,
    message: str,
    emergency_only: bool = False,
) -> list[CareNotification]:
    """Record (and deliver where possible) a notification for each of the patient's caregivers."""
    query = db.query(CareContact).filter(CareContact.user_id == user_id)
    if emergency_only:
        query = query.filter(CareContact.is_emergency.is_(True))
    contacts = query.all()

    created: list[CareNotification] = []
    if not contacts:
        note = CareNotification(user_id=user_id, kind=kind, message=message, status="no_contacts")
        db.add(note)
        created.append(note)
    for contact in contacts:
        status = _send_twilio(contact.phone, message)
        note = CareNotification(
            user_id=user_id,
            contact_id=contact.id,
            kind=kind,
            channel="sms" if status in ("sent", "failed") else "in_app",
            message=message,
            status=status if status != "in_app" else "delivered_in_app",
        )
        db.add(note)
        created.append(note)
    db.flush()
    return created
