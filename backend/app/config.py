from functools import lru_cache
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRETS = {
    "medicare-ai-dev-access-secret-key-2026-change-in-prod",
    "medicare-ai-dev-refresh-secret-key-2026-change-in-prod",
    "replace-with-strong-random-secret-key-min-32-chars",
    "replace-with-strong-refresh-secret-key-min-32-chars",
}


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    APP_NAME: str = "MediCare AI"
    ENVIRONMENT: str = "development"
    FRONTEND_URL: str = "http://localhost:5173"

    DATABASE_URL: str = "postgresql://postgres:newpassword@localhost:5432/medicare_ai"
    REDIS_URL: str = "redis://localhost:6379/0"

    JWT_SECRET_KEY: str = "medicare-ai-dev-access-secret-key-2026-change-in-prod"
    JWT_REFRESH_SECRET_KEY: str = "medicare-ai-dev-refresh-secret-key-2026-change-in-prod"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False

    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_MODEL: str = "google/gemini-4-argon"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    # Token budget per reply. Reasoning models spend part of it thinking before they write, so it must be
    # well above the visible answer length (which the prompt keeps short). It also caps the cost per call.
    LLM_MAX_TOKENS: int = 2000
    # Sent to OpenRouter as reasoning.effort for models that think first: low keeps replies fast and cheap.
    LLM_REASONING_EFFORT: str = "low"
    SENTRY_DSN: str = ""
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""

    # Medical report reading (optional vision-capable model; defaults to LLM_MODEL)
    LLM_VISION_MODEL: str = ""
    # Video consultation rooms for booked appointments
    VIDEO_CALL_BASE_URL: str = "https://meet.jit.si"
    # OpenStreetMap Overpass endpoint for nearby clinics (public instance; self-host for heavy traffic)
    OVERPASS_URL: str = "https://overpass-api.de/api/interpreter"
    # Optional: Geoapify Places (OSM-based, free tier) for reliable nearby clinics; used before Overpass when set
    GEOAPIFY_API_KEY: str = ""

    # Security
    # Extra CORS origin pattern, e.g. r"https://medicare-ai-.*\.vercel\.app". Empty = only FRONTEND_URL origins.
    CORS_ALLOW_ORIGIN_REGEX: str = ""
    # Reverse proxies in front of the API that append to X-Forwarded-For (0 = use the socket address).
    PROXY_HOPS: int = 0
    # Header carrying the real client IP from a CDN in front of the site, e.g. "CF-Connecting-IP" for
    # Cloudflare. Only set it when the server is reachable through that CDN alone (otherwise it can be forged).
    CLIENT_IP_HEADER: str = ""
    RATE_LIMIT_ENABLED: bool = True
    # Max LLM chat requests running at once per worker; extra requests get 503 instead of starving the app.
    MAX_CONCURRENT_CHATS: int = 16

    # Chat answer grounding: RAG snippets below this cosine similarity are not shown to the model.
    RAG_MIN_SIMILARITY: float = 0.35

    # Email (SMTP). With SMTP_HOST empty, emails are logged instead of sent (development).
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_SSL: bool = False  # True for port 465; otherwise STARTTLS is used when the server offers it
    EMAIL_FROM: str = "no-reply@medicare.local"
    EMAIL_FROM_NAME: str = "MediCare AI"
    SUPPORT_PHONE: str = ""
    # Timezone the slot times are in, for emails and calendar invites.
    CLINIC_TIMEZONE: str = "Asia/Kolkata"

    # Appointment reminders
    REMINDERS_ENABLED: bool = True  # background scheduler inside the API process
    REMINDER_POLL_SECONDS: int = 60
    # No day-before reminder during these local hours; it is sent the evening before instead.
    REMINDER_QUIET_START_HOUR: int = 21
    REMINDER_QUIET_END_HOUR: int = 8

    # SMS. Empty provider = SMS is logged, not sent. In India, transactional SMS needs a DLT-registered
    # sender ID and template with your provider before carriers will deliver it.
    SMS_PROVIDER: str = ""  # "twilio"
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    SMS_FROM: str = ""
    SMS_DEFAULT_COUNTRY_CODE: str = "91"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def _refuse_unsafe_production_config(self) -> "Settings":
        """Never run in production with the public default JWT secrets or insecure cookies."""
        if self.ENVIRONMENT.lower() != "production":
            return self
        problems = []
        for name in ("JWT_SECRET_KEY", "JWT_REFRESH_SECRET_KEY"):
            value = getattr(self, name)
            if value in DEV_JWT_SECRETS or len(value) < 32:
                problems.append(f"{name} must be a random secret of at least 32 characters")
        if self.JWT_SECRET_KEY == self.JWT_REFRESH_SECRET_KEY:
            problems.append("JWT_SECRET_KEY and JWT_REFRESH_SECRET_KEY must differ")
        if not self.COOKIE_SECURE:
            problems.append("COOKIE_SECURE must be true")
        if problems:
            raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self

    @property
    def public_app_url(self) -> str:
        """First configured frontend origin, used for links in emails."""
        return self.FRONTEND_URL.split(",")[0].strip().rstrip("/")

    @property
    def sqlalchemy_database_url(self) -> str:
        """Normalize postgresql:// URLs to use psycopg v3 driver when applicable."""
        url = self.DATABASE_URL
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
