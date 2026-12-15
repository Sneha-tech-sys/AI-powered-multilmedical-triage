from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
import sentry_sdk

from app.config import get_settings
from app.routers import admin, appointments, auth, care, chat, doctor_portal, doctors, payments

Path("uploads").mkdir(parents=True, exist_ok=True)

settings = get_settings()

if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        traces_sample_rate=0.2,
        environment=settings.ENVIRONMENT,
    )

app = FastAPI(
    title="MediCare AI API",
    description="Hospital Management System & AI Medical Triage Backend",
    version="1.0.0",
)

frontend_origins = [
    origin.strip().rstrip("/")
    for origin in settings.FRONTEND_URL.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        *frontend_origins,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(doctors.router)
app.include_router(appointments.router)
app.include_router(payments.router)
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(doctor_portal.router)
app.include_router(care.router)
app.include_router(care.family_router)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


@app.get("/api/health", tags=["Health"])
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": settings.APP_NAME}
