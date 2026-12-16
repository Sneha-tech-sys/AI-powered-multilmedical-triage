"""Medical reports: private upload, plain-language AI explanation, grounded lab analysis and trends."""
from pathlib import Path
import uuid

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.health_record import HealthRecord
from app.models.user import User
from app.schemas.report import RecordOut
from app.services.lab_report_service import analyze_lab_report, build_trends
from app.services.metrics_service import record_lab_analysis
from app.services.report_ai_service import explain_record, pdf_text
from app.services.report_explainer import explain_offline, lang_of, looks_medical
from app.utils.dependencies import get_current_user
from app.utils.rate_limit import check_rate_limit

router = APIRouter(prefix="/api/reports", tags=["Medical Reports"])

UPLOAD_DIR = Path("uploads") / "records"
EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "application/pdf": ".pdf"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _own(db: Session, record_id: int, user: User) -> HealthRecord:
    record = db.query(HealthRecord).filter(HealthRecord.id == record_id, HealthRecord.user_id == user.id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Not found.")
    return record


def _analyse(data: bytes, mime: str, language: str) -> tuple[str, dict]:
    """LLM explanation when available, otherwise a rule-based one; always in the chosen language."""
    lang = lang_of(language)
    source_text = pdf_text(data) if mime == "application/pdf" else ""
    if source_text and not looks_medical(source_text):
        # Not a health document (e.g. a CV): don't spend LLM tokens or pretend to explain it.
        return explain_offline(None, lang, source_text, False), {"document_type": "not_medical", "language": lang}

    summary, ai_data = explain_record(data, mime, lang)
    ai_data = dict(ai_data or {})
    # Deterministic layer: parse values from the PDF text layer, classify against reference ranges,
    # and check every number the LLM reported against the source so invented values are flagged.
    lab = analyze_lab_report(source_text, ai_data.get("key_values") or [])
    if lab.values or lab.unverified:
        ai_data["lab_analysis"] = lab.to_dict()
        record_lab_analysis(len(lab.values), len(lab.unverified), bool(lab.critical))
    if not ai_data.get("summary"):
        summary = explain_offline(ai_data.get("lab_analysis"), lang, source_text, mime.startswith("image/"))
        ai_data["explained_by"] = "rules"
    ai_data["language"] = lang
    return summary, ai_data


@router.get("", response_model=list[RecordOut])
def list_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(HealthRecord).filter(HealthRecord.user_id == user.id).order_by(desc(HealthRecord.created_at)).all()


@router.post("", response_model=RecordOut, status_code=201)
async def upload_report(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=200),
    record_type: str = Form(default="report", max_length=30),
    language: str = Form(default="English", max_length=20),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Store a report privately and attach an AI explanation plus a grounded lab analysis."""
    check_rate_limit("report-upload", f"user:{user.id}", limit=20, window_seconds=3600)  # each one calls the LLM
    mime = (file.content_type or "").lower()
    if mime not in EXTENSIONS:
        raise HTTPException(status_code=415, detail="Please upload a JPG, PNG, WEBP image or a PDF.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 10 MB.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOAD_DIR / f"{user.id}_{uuid.uuid4().hex}{EXTENSIONS[mime]}"
    dest.write_bytes(data)

    summary, ai_data = _analyse(data, mime, language)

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
    return record


@router.get("/trends")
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


@router.get("/{record_id}/file")
def download_report(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = _own(db, record_id, user)
    path = Path(record.file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File missing on server.")
    return FileResponse(path, media_type=record.mime_type, filename=f"{record.title}{path.suffix}")


@router.post("/{record_id}/explain", response_model=RecordOut)
def re_explain_report(
    record_id: int,
    language: str = Body(..., embed=True, max_length=20),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explain an already uploaded report again, e.g. in Hindi or Hinglish."""
    record = _own(db, record_id, user)
    path = Path(record.file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File missing on server.")
    summary, ai_data = _analyse(path.read_bytes(), record.mime_type, language)
    record.ai_summary = summary
    record.ai_data = ai_data or None
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", status_code=204)
def delete_report(record_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = _own(db, record_id, user)
    Path(record.file_path).unlink(missing_ok=True)
    db.delete(record)
    db.commit()
