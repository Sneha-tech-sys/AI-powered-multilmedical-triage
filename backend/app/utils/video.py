"""Unguessable per-appointment video consultation room links (Jitsi Meet by default)."""
import hashlib
import hmac

from app.config import get_settings


def video_room_url(appointment_id: int) -> str:
    """Return a stable, hard-to-guess video room URL shared by patient and doctor."""
    settings = get_settings()
    digest = hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"),
        f"appointment-video:{appointment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:20]
    return f"{settings.VIDEO_CALL_BASE_URL.rstrip('/')}/MediCareAI-{appointment_id}-{digest}"
