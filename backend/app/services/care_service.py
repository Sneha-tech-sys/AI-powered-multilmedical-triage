"""Deterministic elder-care logic: local time, dose schedules, vital classification and parsing, overviews."""
from datetime import date, datetime, timedelta, timezone
import re
from typing import Any

from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models.appointment import Appointment
from app.models.care import CheckIn, Medication, MedicationLog, SOSAlert, VitalReading
from app.models.user import User

MISSED_AFTER_MINUTES = 60

VITAL_UNITS: dict[str, str] = {
    "bp": "mmHg",
    "sugar": "mg/dL",
    "pulse": "bpm",
    "spo2": "%",
    "weight": "kg",
    "temperature": "°F",
}

VITAL_LABELS: dict[str, str] = {
    "bp": "Blood Pressure",
    "sugar": "Blood Sugar",
    "pulse": "Pulse",
    "spo2": "Oxygen (SpO2)",
    "weight": "Weight",
    "temperature": "Temperature",
}


def local_tz():
    """Return the configured care timezone, falling back to IST if tz data is unavailable."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(get_settings().CARE_TIMEZONE)
    except Exception:
        return timezone(timedelta(hours=5, minutes=30))


def local_now() -> datetime:
    return datetime.now(local_tz())


def normalize_time(value: str) -> str | None:
    """Normalize '8', '8:5', '08:00', '8 am', '9:30 PM' to 'HH:MM' (24h); None if invalid."""
    text = (value or "").strip().lower().replace(".", ":")
    m = re.fullmatch(r"(\d{1,2})(?::(\d{1,2}))?\s*(am|pm)?", text)
    if not m:
        return None
    hour, minute, meridian = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if meridian == "pm" and hour < 12:
        hour += 12
    if meridian == "am" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


# ----------------------------------------------------------------- vitals


def classify_vital(kind: str, value: float, value2: float | None = None) -> str:
    """Return 'normal', 'low', 'high' or 'critical' using conservative adult reference ranges."""
    if kind == "bp":
        sys_v, dia_v = value, value2 or 0
        if sys_v >= 180 or dia_v >= 120 or sys_v < 80:
            return "critical"
        if sys_v >= 140 or dia_v >= 90:
            return "high"
        if sys_v < 90 or (dia_v and dia_v < 60):
            return "low"
        return "normal"
    if kind == "sugar":
        if value < 54 or value > 400:
            return "critical"
        if value < 70:
            return "low"
        if value > 180:
            return "high"
        return "normal"
    if kind == "pulse":
        if value < 40 or value > 140:
            return "critical"
        if value < 55:
            return "low"
        if value > 100:
            return "high"
        return "normal"
    if kind == "spo2":
        if value < 90:
            return "critical"
        if value < 95:
            return "low"
        return "normal"
    if kind == "temperature":
        f = value if value > 50 else value * 9 / 5 + 32  # accept °C input
        if f >= 103 or f < 95:
            return "critical"
        if f >= 99.5:
            return "high"
        return "normal"
    return "normal"


def format_vital(kind: str, value: float, value2: float | None, unit: str) -> str:
    def num(v: float) -> str:
        return str(int(v)) if float(v).is_integer() else f"{v:.1f}"

    if kind == "bp" and value2 is not None:
        return f"{num(value)}/{num(value2)} {unit}"
    return f"{num(value)} {unit}"


_VITAL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "bp",
        re.compile(
            r"(?:\bbp\b|blood\s*pressure|बीपी|ब्लड\s*प्रेशर)[^\d]{0,20}(\d{2,3})\s*(?:/|over|by|बटा|\s)\s*(\d{2,3})",
            re.IGNORECASE,
        ),
    ),
    ("bp", re.compile(r"\b(\d{2,3})\s*/\s*(\d{2,3})\b")),
    (
        "sugar",
        re.compile(r"(?:sugar|glucose|शुगर|शक्कर)[^\d]{0,20}(\d{2,3})", re.IGNORECASE),
    ),
    (
        "pulse",
        re.compile(r"(?:pulse|heart\s*rate|dhadkan|धड़कन|पल्स)[^\d]{0,20}(\d{2,3})", re.IGNORECASE),
    ),
    (
        "spo2",
        re.compile(r"(?:spo2|oxygen|o2|ऑक्सीजन)[^\d]{0,20}(\d{2,3})", re.IGNORECASE),
    ),
    (
        "weight",
        re.compile(r"(?:weight|wajan|vajan|वजन)[^\d]{0,20}(\d{2,3}(?:\.\d)?)", re.IGNORECASE),
    ),
    (
        "temperature",
        re.compile(
            r"(?:temperature|temp|bukhar|fever|बुखार|तापमान)[^\d]{0,20}(\d{2,3}(?:\.\d)?)",
            re.IGNORECASE,
        ),
    ),
]


def parse_vitals_text(text: str) -> list[dict[str, Any]]:
    """Extract vital readings from free speech like 'aaj BP 140/90 hai aur sugar 160'."""
    found: dict[str, dict[str, Any]] = {}
    for kind, pattern in _VITAL_PATTERNS:
        if kind in found:
            continue
        m = pattern.search(text or "")
        if not m:
            continue
        value = float(m.group(1))
        value2 = float(m.group(2)) if kind == "bp" and m.lastindex and m.lastindex >= 2 else None
        if kind == "bp" and (value2 is None or not (60 <= value <= 260 and 30 <= value2 <= 160)):
            continue
        unit = VITAL_UNITS[kind]
        if kind == "temperature" and value < 50:
            unit = "°C"
        found[kind] = {"kind": kind, "value": value, "value2": value2, "unit": unit}
    return list(found.values())


def create_vital(
    db: Session,
    user_id: int,
    kind: str,
    value: float,
    value2: float | None = None,
    note: str | None = None,
    source: str = "manual",
    unit: str | None = None,
) -> VitalReading:
    reading = VitalReading(
        user_id=user_id,
        kind=kind,
        value=value,
        value2=value2,
        unit=unit or VITAL_UNITS.get(kind, ""),
        note=note,
        source=source,
        status=classify_vital(kind, value, value2),
    )
    db.add(reading)
    db.flush()
    return reading


# ------------------------------------------------------------ medications


def _med_added_at(med: Medication) -> datetime | None:
    if med.created_at is None:
        return None
    created = med.created_at if med.created_at.tzinfo else med.created_at.replace(tzinfo=timezone.utc)
    return created.astimezone(local_tz())


def _is_med_active_on(med: Medication, day: date) -> bool:
    if not med.active:
        return False
    start = med.start_date
    added = _med_added_at(med)
    if start is None and added is not None:
        start = added.date()  # never count days before the medicine was added
    if start and day < start:
        return False
    if med.end_date and day > med.end_date:
        return False
    return True


def doses_for_day(db: Session, user_id: int, day: date | None = None) -> list[dict[str, Any]]:
    """Return every scheduled dose for a day with status taken/skipped/missed/due/upcoming."""
    now = local_now()
    day = day or now.date()
    meds = (
        db.query(Medication)
        .filter(Medication.user_id == user_id, Medication.active.is_(True))
        .order_by(Medication.name)
        .all()
    )
    logs = (
        db.query(MedicationLog)
        .filter(MedicationLog.user_id == user_id, MedicationLog.scheduled_date == day)
        .all()
    )
    log_map = {(log.medication_id, log.scheduled_time): log for log in logs}

    doses: list[dict[str, Any]] = []
    for med in meds:
        if not _is_med_active_on(med, day):
            continue
        for t in sorted(med.times or []):
            log = log_map.get((med.id, t))
            hh, mm = (int(x) for x in t.split(":"))
            scheduled = datetime(day.year, day.month, day.day, hh, mm, tzinfo=now.tzinfo)
            added = _med_added_at(med)
            if not log and med.start_date is None and added and scheduled < added - timedelta(minutes=15):
                continue  # dose time had already passed when the medicine was added
            if log:
                status = log.status
            else:
                if day < now.date() or now > scheduled + timedelta(minutes=MISSED_AFTER_MINUTES):
                    status = "missed"
                elif now >= scheduled - timedelta(minutes=15):
                    status = "due"
                else:
                    status = "upcoming"
            doses.append(
                {
                    "medication_id": med.id,
                    "name": med.name,
                    "dosage": med.dosage,
                    "instructions": med.instructions,
                    "date": day.isoformat(),
                    "time": t,
                    "status": status,
                }
            )
    doses.sort(key=lambda d: d["time"])
    return doses


def log_dose(
    db: Session, user_id: int, medication_id: int, day: date, time_str: str, status: str
) -> MedicationLog:
    log = (
        db.query(MedicationLog)
        .filter(
            MedicationLog.medication_id == medication_id,
            MedicationLog.scheduled_date == day,
            MedicationLog.scheduled_time == time_str,
        )
        .first()
    )
    if log:
        log.status = status
        log.logged_at = datetime.now(timezone.utc)
    else:
        log = MedicationLog(
            medication_id=medication_id,
            user_id=user_id,
            scheduled_date=day,
            scheduled_time=time_str,
            status=status,
        )
        db.add(log)
    db.flush()
    return log


def adherence(db: Session, user_id: int, days: int = 7) -> dict[str, Any]:
    """Percentage of doses taken over the last N days (today included, future doses ignored)."""
    today = local_now().date()
    taken = total = 0
    daily: list[dict[str, Any]] = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        doses = [d for d in doses_for_day(db, user_id, day) if d["status"] not in ("upcoming", "due")]
        day_taken = sum(1 for d in doses if d["status"] == "taken")
        taken += day_taken
        total += len(doses)
        daily.append({"date": day.isoformat(), "taken": day_taken, "total": len(doses)})
    percent = round(taken / total * 100) if total else None
    return {"percent": percent, "taken": taken, "total": total, "daily": daily}


# --------------------------------------------------------------- overview


def latest_vitals(db: Session, user_id: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for kind in VITAL_UNITS:
        r = (
            db.query(VitalReading)
            .filter(VitalReading.user_id == user_id, VitalReading.kind == kind)
            .order_by(desc(VitalReading.recorded_at))
            .first()
        )
        if r:
            out.append(
                {
                    "kind": r.kind,
                    "label": VITAL_LABELS.get(r.kind, r.kind),
                    "value": r.value,
                    "value2": r.value2,
                    "unit": r.unit,
                    "display": format_vital(r.kind, r.value, r.value2, r.unit),
                    "status": r.status,
                    "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
                }
            )
    return out


def upcoming_appointments(db: Session, user_id: int, limit: int = 3) -> list[dict[str, Any]]:
    from app.utils.video import video_room_url

    today = local_now().date()
    appts = (
        db.query(Appointment)
        .options(joinedload(Appointment.doctor))
        .filter(
            Appointment.user_id == user_id,
            Appointment.appointment_date >= today,
            Appointment.status.notin_(["cancelled", "completed"]),
        )
        .order_by(Appointment.appointment_date.asc(), Appointment.slot_time.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": a.id,
            "date": a.appointment_date.isoformat(),
            "time": a.slot_time,
            "status": a.status,
            "reason": a.reason,
            "doctor_name": a.doctor.name if a.doctor else "",
            "specialty": a.doctor.specialty if a.doctor else "",
            "hospital": a.doctor.hospital if a.doctor else "",
            "video_room_url": video_room_url(a.id),
        }
        for a in appts
    ]


def build_overview(db: Session, user: User) -> dict[str, Any]:
    """Everything the patient Care hub and family dashboard need in one payload."""
    today_doses = doses_for_day(db, user.id)
    recent_checkins = (
        db.query(CheckIn)
        .filter(CheckIn.user_id == user.id)
        .order_by(desc(CheckIn.created_at))
        .limit(7)
        .all()
    )
    active_sos = (
        db.query(SOSAlert)
        .filter(SOSAlert.user_id == user.id)
        .order_by(desc(SOSAlert.created_at))
        .limit(5)
        .all()
    )
    today_str = local_now().date().isoformat()
    return {
        "patient": {"id": user.id, "name": user.full_name, "age": user.age},
        "today": today_str,
        "doses": today_doses,
        "dose_counts": {
            s: sum(1 for d in today_doses if d["status"] == s)
            for s in ("taken", "skipped", "missed", "due", "upcoming")
        },
        "adherence": adherence(db, user.id),
        "vitals": latest_vitals(db, user.id),
        "appointments": upcoming_appointments(db, user.id),
        "checkins": [
            {
                "mood": c.mood,
                "message": c.message,
                "ai_reply": c.ai_reply,
                "flags": c.flags or [],
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in recent_checkins
        ],
        "checked_in_today": any(
            c.created_at and c.created_at.astimezone(local_tz()).date().isoformat() == today_str
            for c in recent_checkins
        ),
        "sos": [
            {
                "id": s.id,
                "status": s.status,
                "trigger": s.trigger,
                "message": s.message,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in active_sos
        ],
    }
