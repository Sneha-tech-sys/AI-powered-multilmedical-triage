from datetime import date, timedelta
import os
import sys
from pathlib import Path
from httpx import ASGITransport, AsyncClient
import pytest
import pytest_asyncio

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("LLM_API_KEY", "test-dummy-key")
# Many tests register and log in from the same address; rate limits get their own test.
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("REMINDERS_ENABLED", "false")  # tests call reminder_service directly

from app.database import SessionLocal
from app.main import app
from app.models.doctor import AppointmentSlot, Doctor
from app.models.user import User
from app.utils.security import hash_password


@pytest.fixture(scope="session", autouse=True)
def ensure_seed_doctor_and_slots():
    """Ensure at least one doctor and upcoming unbooked slots exist for CI/local pytest."""
    db = SessionLocal()
    try:
        seed_specs = [
            ("Dr. Test Cardiologist", "Cardiologist", "Test cardiologist specializing in chest pain and hypertension."),
            ("Dr. Test Gastroenterologist", "Gastroenterologist", "Test gastroenterologist specializing in stomach acidity and digestion."),
            ("Dr. Test General Physician", "General Physician", "Test general physician for fever and primary care."),
        ]
        doctors_by_spec: list[Doctor] = []
        for name, spec, bio in seed_specs:
            doc = db.query(Doctor).filter(Doctor.specialty == spec).first()
            if not doc:
                doc = Doctor(
                    name=name,
                    specialty=spec,
                    qualification="MD, DM",
                    experience_years=10,
                    bio=bio,
                    photo_url="/images/doctors/doc-1.jpg",
                    fee=1000,
                    hospital="MediCare Test Hospital",
                    languages=["English", "Hindi"],
                    rating=4.8,
                    available_days=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                    reviews=[],
                )
                db.add(doc)
                db.flush()
            doctors_by_spec.append(doc)

        doctor = db.query(Doctor).first()
        today = date.today()
        for doc in doctors_by_spec:
            existing_open = (
                db.query(AppointmentSlot)
                .filter(
                    AppointmentSlot.doctor_id == doc.id,
                    AppointmentSlot.date >= today + timedelta(days=1),
                    AppointmentSlot.is_booked.is_(False),
                )
                .count()
            )
            if existing_open < 3:
                for offset in range(1, 5):
                    d = today + timedelta(days=offset)
                    for start_t, end_t in [("09:00", "09:30"), ("10:00", "10:30"), ("11:30", "12:00")]:
                        exists = (
                            db.query(AppointmentSlot)
                            .filter(
                                AppointmentSlot.doctor_id == doc.id,
                                AppointmentSlot.date == d,
                                AppointmentSlot.start_time == start_t,
                            )
                            .first()
                        )
                        if not exists:
                            db.add(
                                AppointmentSlot(
                                    doctor_id=doc.id,
                                    date=d,
                                    start_time=start_t,
                                    end_time=end_t,
                                    is_booked=False,
                                )
                            )

        if not db.query(User).filter(User.email == "admin@medicare.local").first():
            db.add(
                User(
                    full_name="MediCare Admin",
                    email="admin@medicare.local",
                    phone="+919876500000",
                    password_hash=hash_password("Admin@123"),
                    role="admin",
                )
            )
        if not db.query(User).filter(User.email == "doctor1@medicare.local").first() and doctor:
            db.add(
                User(
                    full_name=doctor.name,
                    email="doctor1@medicare.local",
                    phone="+919876500001",
                    password_hash=hash_password("Doctor@123"),
                    role="doctor",
                    doctor_id=doctor.id,
                )
            )
        db.commit()
    finally:
        db.close()


@pytest_asyncio.fixture
async def client():
    """Async HTTPX client bound directly to FastAPI ASGI app."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
