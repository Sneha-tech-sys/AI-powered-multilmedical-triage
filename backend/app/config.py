from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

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
