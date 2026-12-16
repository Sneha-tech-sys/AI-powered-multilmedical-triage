"""SMS delivery (Twilio), with phone normalisation for Indian numbers.

Without SMS_PROVIDER the text is logged instead of sent. Callers must keep medical details (reason for
visit, diagnosis) out of SMS: it shows on lock screens and on phones shared within a family.
"""
from __future__ import annotations

import logging
import re
from typing import Literal

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

SmsResult = Literal["sent", "logged", "failed", "invalid_number"]


def normalize_phone(raw: str | None, default_country_code: str = "91") -> str | None:
    """Return an E.164 number (+919876543210) or None when the number cannot be trusted."""
    if not raw:
        return None
    has_plus = raw.strip().startswith("+")
    digits = re.sub(r"\D", "", raw)
    if has_plus:
        return f"+{digits}" if 8 <= len(digits) <= 15 else None
    if digits.startswith("00"):
        digits = digits[2:]
        return f"+{digits}" if 8 <= len(digits) <= 15 else None
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        if default_country_code == "91" and digits[0] not in "6789":
            return None  # not an Indian mobile number; a landline cannot receive SMS
        return f"+{default_country_code}{digits}"
    if len(digits) == 12 and digits.startswith(default_country_code):
        return f"+{digits}"
    return None


def send_sms(phone: str | None, text: str) -> SmsResult:
    settings = get_settings()
    to = normalize_phone(phone, settings.SMS_DEFAULT_COUNTRY_CODE)
    if not to:
        return "invalid_number"
    if settings.SMS_PROVIDER.lower() != "twilio" or not settings.TWILIO_ACCOUNT_SID:
        logger.info("SMS (provider not configured, not sent) to=%s***: %s", to[:6], text)
        return "logged"
    try:
        resp = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json",
            auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
            data={"From": settings.SMS_FROM, "To": to, "Body": text},
            timeout=15.0,
        )
        if resp.status_code in (200, 201):
            return "sent"
        logger.warning("SMS to %s*** failed (%s): %s", to[:6], resp.status_code, resp.text[:300])
    except httpx.HTTPError as exc:
        logger.warning("SMS to %s*** failed: %s", to[:6], exc)
    return "failed"
