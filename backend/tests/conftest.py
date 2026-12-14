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

from app.database import SessionLocal
from app.main import app
from app.models.doctor import AppointmentSlot, Doctor


@pytest.fixture(scope="session", autouse=True)
def ensure_seed_doctor_and_slots():
    """Ensure at least one doctor and upcoming unbooked slots exist for CI/local pytest."""
    db = SessionLocal()
    try:
        doctor = db.query(Doctor).first()
        if not doctor:
            doctor = Doctor(
                name="Dr. Test Cardiologist",
                specialty="Cardiologist",
                qualification="MD, DM",
                experience_years=10,
                bio="Test cardiologist specializing in chest pain and hypertension.",
                photo_url="/images/doctors/doc-1.jpg",
                fee=1000,
                hospital="MediCare Test Hospital",
                languages=["English", "Hindi"],
                rating=4.8,
                available_days=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                reviews=[],
            )
            db.add(doctor)
            db.flush()

        today = date.today()
        existing_open = (
            db.query(AppointmentSlot)
            .filter(
                AppointmentSlot.doctor_id == doctor.id,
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
                            AppointmentSlot.doctor_id == doctor.id,
                            AppointmentSlot.date == d,
                            AppointmentSlot.start_time == start_t,
                        )
                        .first()
                    )
                    if not exists:
                        db.add(
                            AppointmentSlot(
                                doctor_id=doctor.id,
                                date=d,
                                start_time=start_t,
                                end_time=end_t,
                                is_booked=False,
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
