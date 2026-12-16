"""Transactional patient emails: appointment confirmed / rescheduled / cancelled.

The email is built inside the request (while the DB session is open) into a plain dict, then sent
from a FastAPI background task, so a slow or failing mail server never delays or breaks a booking.
Without SMTP_HOST the message is logged instead of sent, which keeps local development and tests offline.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
import html
import logging
import smtplib
import ssl
import time
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.appointment import Appointment
from app.models.doctor import AppointmentSlot
from app.utils.video import video_room_url

logger = logging.getLogger(__name__)

EmailKind = Literal["confirmed", "rescheduled", "cancelled", "reminder_24h", "reminder_2h"]

SEND_ATTEMPTS = 3
DEFAULT_SLOT_MINUTES = 30


def _one_line(value: Any) -> str:
    """Collapse whitespace so user-controlled text can never inject extra email headers."""
    return " ".join(str(value or "").split())


def booking_reference(appointment_id: int) -> str:
    return f"MC-{appointment_id:06d}"


def _slot_window(db: Session, appt: Appointment, tz: ZoneInfo) -> tuple[datetime, datetime]:
    hour, minute = (int(p) for p in appt.slot_time.split(":")[:2])
    start = datetime(
        appt.appointment_date.year, appt.appointment_date.month, appt.appointment_date.day,
        hour, minute, tzinfo=tz,
    )
    slot = (
        db.query(AppointmentSlot)
        .filter(
            AppointmentSlot.doctor_id == appt.doctor_id,
            AppointmentSlot.date == appt.appointment_date,
            AppointmentSlot.start_time == appt.slot_time,
        )
        .first()
    )
    end = start + timedelta(minutes=DEFAULT_SLOT_MINUTES)
    if slot and slot.end_time:
        try:
            eh, em = (int(p) for p in slot.end_time.split(":")[:2])
            candidate = start.replace(hour=eh, minute=em)
            if candidate > start:
                end = candidate
        except ValueError:
            pass
    return start, end


def build_appointment_email(
    db: Session,
    appt: Appointment,
    kind: EmailKind,
    cancelled_by: Literal["patient", "doctor"] | None = None,
    late_cancel: bool = False,
) -> dict[str, Any] | None:
    """Collect everything the patient needs into a plain dict (safe to hand to a background task)."""
    settings = get_settings()
    user = appt.user
    doctor = appt.doctor
    if not user or not user.email or not doctor:
        return None

    tz = ZoneInfo(settings.CLINIC_TIMEZONE)
    start, end = _slot_window(db, appt, tz)
    paid = sorted(
        (p for p in (appt.payments or []) if p.status == "success"),
        key=lambda p: p.created_at or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )
    payment = paid[0] if paid else None
    location = ", ".join(p for p in (doctor.hospital, doctor.address, doctor.city) if p)

    return {
        "kind": kind,
        "cancelled_by": cancelled_by,
        "late_cancel": late_cancel,
        "to_email": user.email,
        "patient_name": _one_line(user.full_name),
        "reference": booking_reference(appt.id),
        "appointment_id": appt.id,
        "doctor_name": _one_line(doctor.name),
        "specialty": _one_line(doctor.specialty),
        "qualification": _one_line(doctor.qualification),
        "location": _one_line(location),
        "start_iso": start.isoformat(),
        "end_iso": end.isoformat(),
        "date_label": start.strftime("%A, %d %B %Y"),
        "time_label": f"{start.strftime('%I:%M %p').lstrip('0')} – {end.strftime('%I:%M %p').lstrip('0')}",
        "tz_label": settings.CLINIC_TIMEZONE,
        "reason": _one_line(appt.reason),
        "patient_age": appt.patient_age,
        "patient_gender": _one_line(appt.patient_gender),
        "fee": doctor.fee,
        "amount_paid": payment.amount if payment else None,
        "payment_ref": _one_line(payment.transaction_id) if payment else None,
        "video_url": video_room_url(appt.id) if kind != "cancelled" else None,
        "dashboard_url": f"{settings.public_app_url}/dashboard",
        "support_phone": settings.SUPPORT_PHONE,
    }


# ---------------------------------------------------------------- rendering

_SUBJECTS = {
    "confirmed": "Appointment confirmed: {doctor_name}, {date_label} at {start_time}",
    "rescheduled": "Appointment rescheduled: {doctor_name}, {date_label} at {start_time}",
    "cancelled": "Appointment cancelled: {doctor_name}, {date_label}",
    "reminder_24h": "Reminder: {doctor_name}, {date_label} at {start_time}",
    "reminder_2h": "Starting soon: {doctor_name} today at {start_time}",
}

_INTROS = {
    "confirmed": "Your appointment is confirmed. Here are the details.",
    "rescheduled": "Your appointment has been moved to a new time. Here are the updated details.",
    "cancelled": "Your appointment has been cancelled.",
    "reminder_24h": "This is a reminder of your upcoming appointment.",
    "reminder_2h": "Your appointment starts in about 2 hours.",
}


def _detail_rows(d: dict[str, Any]) -> list[tuple[str, str]]:
    rows = [
        ("Booking ID", d["reference"]),
        ("Doctor", f"{d['doctor_name']} ({d['specialty']})"),
        ("Date", d["date_label"]),
        ("Time", f"{d['time_label']} ({d['tz_label']})"),
    ]
    if d["location"]:
        rows.append(("Where", d["location"]))
    if d["video_url"]:
        rows.append(("Video consult", d["video_url"]))
    rows.append(("Patient", f"{d['patient_name']}, {d['patient_age']} yrs, {d['patient_gender']}"))
    if d["reason"]:
        rows.append(("Reason for visit", d["reason"]))
    if d["amount_paid"] is not None:
        rows.append(("Amount paid", f"₹{d['amount_paid']}"))
        if d["payment_ref"]:
            rows.append(("Payment reference", d["payment_ref"]))
    else:
        rows.append(("Consultation fee", f"₹{d['fee']}"))
    return rows


def _notes(d: dict[str, Any]) -> list[str]:
    if d["kind"] == "cancelled":
        notes = []
        if d["cancelled_by"] == "doctor":
            notes.append("The doctor was unable to keep this appointment. We are sorry for the inconvenience.")
        if d["amount_paid"] is not None:
            if d.get("late_cancel"):
                notes.append("This was cancelled less than 24 hours before the appointment, so the fee is not refundable.")
            else:
                notes.append("Your payment is eligible for a refund to the original payment method.")
        notes.append(f"You can book another slot any time: {d['dashboard_url']}")
        return notes
    if d["kind"].startswith("reminder"):
        notes = []
        if d["kind"] == "reminder_2h" and d["video_url"]:
            notes.append(f"For a video consult, join here a few minutes early: {d['video_url']}")
        else:
            notes.append("Please arrive 10 minutes early with your previous prescriptions, reports and a photo ID.")
        notes.append(
            "Can't come? Please reschedule or cancel now, so another patient can have this slot: "
            f"{d['dashboard_url']}"
        )
        return notes
    return [
        "Please arrive 10 minutes early, or join the video link a few minutes before the start time.",
        "Bring your previous prescriptions, lab reports and a photo ID.",
        "Free cancellation up to 24 hours before the appointment.",
        f"View, reschedule or cancel: {d['dashboard_url']}",
    ]


def render_email(d: dict[str, Any]) -> tuple[str, str, str]:
    """Return (subject, plain-text body, HTML body). All values are HTML-escaped in the HTML part."""
    start_time = d["time_label"].split(" – ")[0]
    subject = _SUBJECTS[d["kind"]].format(start_time=start_time, **d)
    rows = _detail_rows(d)
    notes = _notes(d)
    emergency = "In a medical emergency, do not wait for your appointment: call 108 or 112."
    support = f" or call {d['support_phone']}" if d["support_phone"] else ""

    text_lines = [f"Hello {d['patient_name']},", "", _INTROS[d["kind"]], ""]
    text_lines += [f"{label}: {value}" for label, value in rows]
    text_lines += [""] + [f"- {n}" for n in notes]
    text_lines += ["", emergency, "", f"Questions? Reply to this email{support}.", "", "MediCare AI"]
    text_body = "\n".join(text_lines)

    e = html.escape
    accent = "#b91c1c" if d["kind"] == "cancelled" else "#0f766e"
    row_html = "".join(
        f'<tr><td style="padding:6px 12px 6px 0;color:#64748b;white-space:nowrap;vertical-align:top">{e(label)}</td>'
        f'<td style="padding:6px 0;color:#0f172a">'
        + (f'<a href="{e(value)}" style="color:{accent}">{e(value)}</a>' if value.startswith("http") else e(value))
        + "</td></tr>"
        for label, value in rows
    )
    notes_html = "".join(f'<li style="margin:4px 0">{e(n)}</li>' for n in notes)
    html_body = f"""<!DOCTYPE html>
<html><body style="margin:0;background:#f1f5f9;font-family:Segoe UI,Arial,sans-serif;font-size:15px;line-height:1.5">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" style="max-width:560px;background:#ffffff;border-radius:12px;overflow:hidden">
<tr><td style="background:{accent};color:#ffffff;padding:18px 24px;font-size:18px;font-weight:600">{e(subject)}</td></tr>
<tr><td style="padding:24px">
<p style="margin:0 0 12px">Hello {e(d['patient_name'])},</p>
<p style="margin:0 0 16px">{e(_INTROS[d['kind']])}</p>
<table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;margin-bottom:16px">{row_html}</table>
<ul style="padding-left:18px;margin:0 0 16px;color:#334155">{notes_html}</ul>
<p style="margin:0 0 16px;padding:10px 12px;background:#fef2f2;color:#991b1b;border-radius:8px">{e(emergency)}</p>
<p style="margin:0;color:#64748b;font-size:13px">Questions? Reply to this email{e(support)}. This is an automated message from MediCare AI.</p>
</td></tr></table></td></tr></table></body></html>"""
    return subject, text_body, html_body


def _ics_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics(d: dict[str, Any]) -> str:
    """iCalendar invite so the appointment lands in the patient's calendar (or is removed on cancel)."""
    fmt = "%Y%m%dT%H%M%SZ"
    start = datetime.fromisoformat(d["start_iso"]).astimezone(timezone.utc)
    end = datetime.fromisoformat(d["end_iso"]).astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    cancelled = d["kind"] == "cancelled"
    description = f"Booking {d['reference']}. Reason: {d['reason']}."
    if d["video_url"]:
        description += f" Video consult: {d['video_url']}"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MediCare AI//Appointments//EN",
        f"METHOD:{'CANCEL' if cancelled else 'PUBLISH'}",
        "BEGIN:VEVENT",
        f"UID:appointment-{d['appointment_id']}@medicare-ai",
        f"SEQUENCE:{int(now.timestamp())}",
        f"DTSTAMP:{now.strftime(fmt)}",
        f"DTSTART:{start.strftime(fmt)}",
        f"DTEND:{end.strftime(fmt)}",
        f"SUMMARY:{_ics_escape('Appointment with ' + d['doctor_name'])}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"LOCATION:{_ics_escape(d['location'] or 'Video consultation')}",
        f"STATUS:{'CANCELLED' if cancelled else 'CONFIRMED'}",
    ]
    if not cancelled:
        lines += ["BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", "DESCRIPTION:Doctor appointment in 2 hours", "END:VALARM"]
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"


def build_message(d: dict[str, Any]) -> EmailMessage:
    settings = get_settings()
    subject, text_body, html_body = render_email(d)
    msg = EmailMessage()
    msg["Subject"] = _one_line(subject)
    msg["From"] = formataddr((settings.EMAIL_FROM_NAME, settings.EMAIL_FROM))
    msg["To"] = d["to_email"]
    msg["Message-ID"] = make_msgid(domain=settings.EMAIL_FROM.split("@")[-1] or "medicare.local")
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    msg.add_attachment(
        build_ics(d).encode("utf-8"),
        maintype="text",
        subtype="calendar",
        filename=f"appointment-{d['reference']}.ics",
    )
    return msg


# ---------------------------------------------------------------- sending

def _smtp_send(msg: EmailMessage) -> None:
    settings = get_settings()
    context = ssl.create_default_context()
    if settings.SMTP_USE_SSL:
        server: smtplib.SMTP = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15, context=context)
    else:
        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15)
    with server:
        if not settings.SMTP_USE_SSL:
            server.ehlo()
            if server.has_extn("starttls"):
                server.starttls(context=context)
                server.ehlo()
        if settings.SMTP_USERNAME:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(msg)


def deliver_email(d: dict[str, Any] | None, attempts: int = SEND_ATTEMPTS) -> str:
    """Send one appointment email. Returns "sent", "logged" (SMTP not configured), "rejected" or "failed"."""
    if not d:
        return "failed"
    settings = get_settings()
    try:
        msg = build_message(d)
    except Exception:
        logger.exception("Could not build %s email for appointment %s", d.get("kind"), d.get("appointment_id"))
        return "failed"

    if not settings.SMTP_HOST:
        logger.info(
            "Email (SMTP not configured, not sent) to=%s subject=%r", d["to_email"], msg["Subject"]
        )
        return "logged"

    for attempt in range(1, attempts + 1):
        try:
            _smtp_send(msg)
            logger.info("Sent %s email for appointment %s", d["kind"], d["appointment_id"])
            return "sent"
        except (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused) as exc:
            # Retrying will not fix bad credentials or a rejected address.
            logger.error("Email for appointment %s rejected: %s", d["appointment_id"], exc)
            return "rejected"
        except Exception as exc:
            logger.warning("Email attempt %s/%s failed for appointment %s: %s",
                           attempt, attempts, d["appointment_id"], exc)
            if attempt < attempts:
                time.sleep(2 ** attempt)
    return "failed"


def send_appointment_email(d: dict[str, Any] | None) -> bool:
    """Background-task entry point for booking emails. Never raises."""
    return deliver_email(d) == "sent"
