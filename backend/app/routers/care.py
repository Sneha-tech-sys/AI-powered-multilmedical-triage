"""Elder-care API: medicines & reminders, vitals, health records, family caregivers, SOS, check-ins,
the Saathi voice assistant, and the public read-only family dashboard."""
from datetime import date, timedelta
from pathlib import Path
import secrets
import uuid

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.care import (
    CareContact,
    CareNotification,
    CheckIn,
    HealthRecord,
    Medication,
    SOSAlert,
    VitalReading,
)
from app.models.user import User
from app.schemas.care import (
    AssistantIn,
    CheckInIn,
    ContactIn,
    ContactOut,
    DoseLogIn,
    MedicationIn,
    MedicationOut,
    RecordOut,
    SOSIn,
    SummarySendIn,
    VitalIn,
    VitalOut,
    VoiceTextIn,
)
from app.services.care_agent_service import create_sos, run_care_agent
from app.services.care_ai_service import (
    checkin_reply,
    explain_record,
    extract_prescription,
    family_summary,
    pdf_text,
)
from app.services.lab_report_service import analyze_lab_report, build_trends
from app.services.metrics_service import record_lab_analysis
from app.services.care_service import (
    VITAL_LABELS,
    build_overview,
    create_vital,
    doses_for_day,
    format_vital,
    local_now,
    log_dose,
    parse_vitals_text,
)
from app.services.notification_service import notify_contacts
from app.utils.dependencies import get_current_user

router = APIRouter(prefix="/api/care", tags=["Elder Care"])
family_router = APIRouter(prefix="/api/family", tags=["Family Dashboard"])

UPLOAD_DIR = Path("uploads") / "records"
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _own(db: Session, model, obj_id: int, user: User):
    obj = db.query(model).filter(model.id == obj_id, model.user_id == user.id).first()
    if not obj:
        raise HTTPException(status_code=404, detail="Not found.")
    return obj


async def _read_upload(file: UploadFile) -> tuple[bytes, str]:
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail="Please upload a JPG, PNG, WEBP image or a PDF.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 10 MB.")
    return data, mime


# --------------------------------------------------------------- overview


@router.get("/overview")
def care_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Today's doses, adherence, latest vitals, appointments, check-ins and SOS in one call."""
    return build_overview(db, user)


# ------------------------------------------------------------ medications


@router.get("/medications", response_model=list[MedicationOut])
def list_medications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(Medication)
        .filter(Medication.user_id == user.id)
        .order_by(desc(Medication.active), Medication.name)
        .all()
    )


@router.post("/medications", response_model=MedicationOut, status_code=201)
def add_medication(payload: MedicationIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    med = Medication(user_id=user.id, **payload.model_dump())
    db.add(med)
    db.commit()
    db.refresh(med)
    return med


@router.put("/medications/{med_id}", response_model=MedicationOut)
def update_medication(
    med_id: int, payload: MedicationIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    med = _own(db, Medication, med_id, user)
    for key, value in payload.model_dump().items():
        setattr(med, key, value)
    db.commit()
    db.refresh(med)
    return med


@router.delete("/medications/{med_id}", status_code=204)
def delete_medication(med_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_own(db, Medication, med_id, user))
    db.commit()


@router.get("/medications/today")
def today_doses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"date": local_now().date().isoformat(), "doses": doses_for_day(db, user.id)}


@router.post("/medications/{med_id}/log")
def log_medication_dose(
    med_id: int, payload: DoseLogIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    med = _own(db, Medication, med_id, user)
    if payload.time not in (med.times or []):
        raise HTTPException(status_code=400, detail="That time is not in this medicine's schedule.")
    if payload.date > local_now().date():
        raise HTTPException(status_code=400, detail="Cannot log a future dose.")
    log_dose(db, user.id, med.id, payload.date, payload.time, payload.status)
    db.commit()
    return {"ok": True, "doses": doses_for_day(db, user.id, payload.date)}


@router.post("/medications/scan")
async def scan_prescription(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    """Read medicines from a prescription photo/PDF. Nothing is saved: the patient reviews first."""
    data, mime = await _read_upload(file)
    meds = extract_prescription(data, mime)
    return {
        "medicines": meds,
        "note": (
            "Please check every medicine with your prescription before saving."
            if meds
            else "Couldn't read medicines from this file. Please add them manually."
        ),
    }


# ----------------------------------------------------------------- vitals


@router.get("/vitals", response_model=list[VitalOut])
def list_vitals(
    kind: str | None = None,
    days: int = Query(default=30, ge=1, le=365),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    since = local_now() - timedelta(days=days)
    q = db.query(VitalReading).filter(VitalReading.user_id == user.id, VitalReading.recorded_at >= since)
    if kind:
        q = q.filter(VitalReading.kind == kind)
    return q.order_by(VitalReading.recorded_at.asc()).all()


def _alert_if_critical(db: Session, user: User, reading: VitalReading) -> None:
    if reading.status == "critical":
        notify_contacts(
            db,
            user.id,
            "abnormal_vital",
            f"MediCare AI: {user.full_name} recorded {VITAL_LABELS[reading.kind]} "
            f"{format_vital(reading.kind, reading.value, reading.value2, reading.unit)} — this is in a critical range. "
            "Please check on them.",
            emergency_only=True,
        )


@router.post("/vitals", response_model=VitalOut, status_code=201)
def add_vital(payload: VitalIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.kind == "bp" and payload.value2 is None:
        raise HTTPException(status_code=422, detail="Blood pressure needs both numbers, e.g. 130/85.")
    reading = create_vital(db, user.id, payload.kind, payload.value, payload.value2, payload.note)
    _alert_if_critical(db, user, reading)
    db.commit()
    db.refresh(reading)
    return reading


@router.post("/vitals/parse")
def parse_vitals(payload: VoiceTextIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Turn spoken text like 'BP 140/90 aur sugar 160' into readings (saved when save=true)."""
    parsed = parse_vitals_text(payload.text)
    saved = []
    if payload.save:
        for p in parsed:
            reading = create_vital(db, user.id, p["kind"], p["value"], p["value2"], source="voice", unit=p["unit"])
            _alert_if_critical(db, user, reading)
            saved.append(reading)
        db.commit()
        for r in saved:
            db.refresh(r)
    return {
        "parsed": parsed,
        "saved": [VitalOut.model_validate(r).model_dump(mode="json") for r in saved],
    }


@router.delete("/vitals/{vital_id}", status_code=204)
def delete_vital(vital_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_own(db, VitalReading, vital_id, user))
    db.commit()


# ---------------------------------------------------------------- records


@router.get("/records", response_model=list[RecordOut])
def list_records(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(HealthRecord).filter(HealthRecord.user_id == user.id).order_by(desc(HealthRecord.created_at)).all()


@router.post("/records", response_model=RecordOut, status_code=201)
async def upload_record(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=200),
    record_type: str = Form(default="report", max_length=30),
    language: str = Form(default="Hinglish", max_length=20),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Store a report/prescription privately and attach a plain-language AI explanation."""
    data, mime = await _read_upload(file)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "application/pdf": ".pdf"}[mime]
    dest = UPLOAD_DIR / f"{user.id}_{uuid.uuid4().hex}{ext}"
    dest.write_bytes(data)

    summary, ai_data = explain_record(data, mime, language)
    ai_data = dict(ai_data or {})
    # Deterministic layer: parse values from the PDF text layer, classify against reference ranges,
    # and check every number the LLM reported against the source so invented values are flagged.
    source_text = pdf_text(data) if mime == "application/pdf" else ""
    lab = analyze_lab_report(source_text, ai_data.get("key_values") or [])
    if lab.values or lab.unverified:
        ai_data["lab_analysis"] = lab.to_dict()
        record_lab_analysis(len(lab.values), len(lab.unverified), bool(lab.critical))
    record = HealthRecord(
        user_id=user.id,
        title=title.strip(),
        record_type=record_type.strip() or "report",
        file_path=str(dest).replace("\\", "/"),
        mime_type=mime,
        ai_summary=summary,
        ai_data=ai_data or None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    if lab.critical:
        notify_contacts(
            db,
            user.id,
            "critical_lab",
            f"MediCare AI: {user.full_name}'s report \"{record.title}\" shows a critical value "
            f"({'; '.join(lab.critical)}). Please contact their doctor soon.",
            emergency_only=True,
        )
        db.commit()
    return record


@router.get("/labs/trends")
def lab_trends(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Lab values across all uploaded reports, grouped by test, for trend charts."""
    rows = (
        db.query(HealthRecord.created_at, HealthRecord.ai_data)
        .filter(HealthRecord.user_id == user.id, HealthRecord.ai_data.isnot(None))
        .order_by(HealthRecord.created_at)
        .all()
    )
    series = build_trends([(created.date().isoformat(), data) for created, data in rows])
    return {"tests": list(series.values())}


@router.get("/records/{record_id}/file")
def download_record(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = _own(db, HealthRecord, record_id, user)
    path = Path(record.file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File missing on server.")
    return FileResponse(path, media_type=record.mime_type, filename=f"{record.title}{path.suffix}")


@router.delete("/records/{record_id}", status_code=204)
def delete_record(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = _own(db, HealthRecord, record_id, user)
    Path(record.file_path).unlink(missing_ok=True)
    db.delete(record)
    db.commit()


# --------------------------------------------------------------- contacts


@router.get("/contacts", response_model=list[ContactOut])
def list_contacts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(CareContact).filter(CareContact.user_id == user.id).order_by(CareContact.created_at).all()


@router.post("/contacts", response_model=ContactOut, status_code=201)
def add_contact(payload: ContactIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.query(CareContact).filter(CareContact.user_id == user.id).count() >= 10:
        raise HTTPException(status_code=400, detail="You can add up to 10 family contacts.")
    contact = CareContact(user_id=user.id, share_token=secrets.token_urlsafe(24), **payload.model_dump())
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.delete("/contacts/{contact_id}", status_code=204)
def delete_contact(contact_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_own(db, CareContact, contact_id, user))
    db.commit()


@router.post("/contacts/{contact_id}/rotate-link", response_model=ContactOut)
def rotate_contact_link(contact_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Invalidate a family member's dashboard link and issue a new one."""
    contact = _own(db, CareContact, contact_id, user)
    contact.share_token = secrets.token_urlsafe(24)
    db.commit()
    db.refresh(contact)
    return contact


@router.get("/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notes = (
        db.query(CareNotification)
        .filter(CareNotification.user_id == user.id)
        .order_by(desc(CareNotification.created_at))
        .limit(30)
        .all()
    )
    return [
        {
            "id": n.id,
            "kind": n.kind,
            "channel": n.channel,
            "message": n.message,
            "status": n.status,
            "created_at": n.created_at,
        }
        for n in notes
    ]


# -------------------------------------------------------------------- SOS


@router.post("/sos", status_code=201)
def raise_sos(payload: SOSIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alert = create_sos(
        db,
        user,
        payload.message or "Needs urgent help.",
        trigger=payload.trigger,
        lat=payload.latitude,
        lng=payload.longitude,
    )
    db.commit()
    contacts = db.query(CareContact).filter(CareContact.user_id == user.id, CareContact.is_emergency.is_(True)).count()
    return {
        "id": alert.id,
        "status": alert.status,
        "contacts_alerted": contacts,
        "emergency_numbers": {"ambulance": "108", "emergency": "112"},
    }


@router.post("/sos/{sos_id}/resolve")
def resolve_sos(sos_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alert = _own(db, SOSAlert, sos_id, user)
    if alert.status == "active":
        alert.status = "resolved"
        notify_contacts(
            db, user.id, "sos_resolved", f"MediCare AI: {user.full_name} marked their SOS as resolved — they are safe.",
            emergency_only=True,
        )
    db.commit()
    return {"id": alert.id, "status": alert.status}


# --------------------------------------------------------------- check-in


@router.post("/checkin", status_code=201)
def daily_checkin(payload: CheckInIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    first_name = (user.full_name or "").split(" ")[0] or "Friend"
    reply, flags = checkin_reply(first_name, payload.mood, payload.message or "", payload.language)
    # Escalate to family on risk, or after 3 low-mood check-ins in a row
    recent = db.query(CheckIn).filter(CheckIn.user_id == user.id).order_by(desc(CheckIn.created_at)).limit(2).all()
    checkin = CheckIn(user_id=user.id, mood=payload.mood, message=payload.message, ai_reply=reply, flags=flags)
    db.add(checkin)
    low_streak = payload.mood <= 2 and len(recent) == 2 and all(c.mood <= 2 for c in recent)
    if "self_harm_risk" in flags:
        notify_contacts(
            db, user.id, "wellbeing_urgent",
            f"MediCare AI: {user.full_name} shared something worrying in today's check-in. Please call them now. "
            "Tele-MANAS helpline: 14416.",
            emergency_only=True,
        )
    elif low_streak or "physical_complaint" in flags:
        notify_contacts(
            db, user.id, "wellbeing",
            f"MediCare AI: {user.full_name} "
            + ("has felt low for several days" if low_streak else "mentioned pain/dizziness in today's check-in")
            + ". A call from you would help.",
        )
    db.commit()
    db.refresh(checkin)
    return {
        "id": checkin.id,
        "mood": checkin.mood,
        "ai_reply": checkin.ai_reply,
        "flags": flags,
        "family_notified": bool("self_harm_risk" in flags or low_streak or "physical_complaint" in flags),
        "created_at": checkin.created_at,
    }


# ----------------------------------------------------------- AI summary


@router.get("/summary")
def ai_summary(
    language: str = "Hinglish", user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return {"summary": family_summary(build_overview(db, user), language)}


@router.post("/summary/send")
def send_summary(payload: SummarySendIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    summary = family_summary(build_overview(db, user), payload.language)
    notes = notify_contacts(db, user.id, "daily_summary", summary)
    db.commit()
    return {"summary": summary, "sent_to": sum(1 for n in notes if n.contact_id)}


# -------------------------------------------------------------- assistant


@router.post("/assistant")
def saathi_assistant(payload: AssistantIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """One turn with the Saathi voice agent (acts on this patient's medicines, vitals, bookings, family)."""
    return run_care_agent(
        db,
        user,
        payload.message,
        history=[t.model_dump() for t in payload.history],
        language=payload.language,
    )


# -------------------------------------------------------------- scheduler


@router.post("/reminders/run")
def run_reminders(x_cron_secret: str = Header(default=""), db: Session = Depends(get_db)):
    """Persist missed doses and alert family. Call from a scheduler with header X-Cron-Secret."""
    secret = get_settings().CRON_SECRET
    if not secret or not secrets.compare_digest(x_cron_secret, secret):
        raise HTTPException(status_code=403, detail="Forbidden.")
    today = local_now().date()
    user_ids = [row[0] for row in db.query(Medication.user_id).filter(Medication.active.is_(True)).distinct()]
    alerted = 0
    for uid in user_ids:
        user = db.get(User, uid)
        missed = [d for d in doses_for_day(db, uid, today) if d["status"] == "missed"]
        for d in missed:
            log_dose(db, uid, d["medication_id"], today, d["time"], "missed")
        if missed and user:
            names = ", ".join(f"{d['name']} ({d['time']})" for d in missed)
            notify_contacts(db, uid, "missed_dose", f"MediCare AI: {user.full_name} missed: {names}.")
            alerted += 1
    db.commit()
    return {"patients_checked": len(user_ids), "patients_alerted": alerted}


# ------------------------------------------------------- family dashboard


@family_router.get("/{token}")
def family_dashboard(token: str, db: Session = Depends(get_db)):
    """Read-only caregiver view, authorised by the private link token the patient shared."""
    contact = db.query(CareContact).filter(CareContact.share_token == token).first() if len(token) >= 20 else None
    if not contact:
        raise HTTPException(status_code=404, detail="This family link is invalid or has been revoked.")
    user = db.get(User, contact.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Patient not found.")
    overview = build_overview(db, user)
    notes = (
        db.query(CareNotification)
        .filter(CareNotification.user_id == user.id)
        .order_by(desc(CareNotification.created_at))
        .limit(15)
        .all()
    )
    overview["viewer"] = {"name": contact.name, "relation": contact.relation}
    overview["alerts"] = [
        {"kind": n.kind, "message": n.message, "created_at": n.created_at} for n in notes if n.kind != "daily_summary"
    ]
    overview["patient"]["phone"] = user.phone
    return overview
