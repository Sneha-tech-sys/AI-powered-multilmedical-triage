from contextlib import asynccontextmanager
import logging
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
import sentry_sdk

from app.config import get_settings
from app.services.reminder_service import start_reminder_worker, stop_reminder_worker
from app.routers import admin, appointments, auth, chat, doctor_portal, doctors, payments, reports

Path("uploads").mkdir(parents=True, exist_ok=True)

settings = get_settings()

# Uvicorn only configures its own loggers, so the app's INFO lines (emails and SMS sent, reminders)
# were dropped. Send them to stdout so `docker logs` shows what was delivered.
_app_logger = logging.getLogger("app")
if not _app_logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    _app_logger.addHandler(_handler)
    _app_logger.setLevel(logging.INFO)
    _app_logger.propagate = False

if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        traces_sample_rate=0.2,
        environment=settings.ENVIRONMENT,
    )

@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.REMINDERS_ENABLED:
        start_reminder_worker()
    yield
    stop_reminder_worker()


app = FastAPI(
    lifespan=lifespan,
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
    # Never a wildcard like any *.vercel.app: with credentials, any site matching it could act as a logged-in user.
    allow_origin_regex=settings.CORS_ALLOW_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Idempotency-Key"],
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if not request.url.path.startswith(("/docs", "/redoc")):
        # JSON API: nothing to render, so forbid all content if a response is ever opened as a page.
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    if settings.COOKIE_SECURE:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    # Patient data must not sit in shared or browser caches.
    if request.url.path.startswith("/api/") and request.url.path != "/api/health":
        response.headers.setdefault("Cache-Control", "no-store")
    return response

app.include_router(auth.router)
app.include_router(doctors.router)
app.include_router(appointments.router)
app.include_router(payments.router)
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(doctor_portal.router)
app.include_router(reports.router)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


@app.get("/api/health", tags=["Health"])
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": settings.APP_NAME}
