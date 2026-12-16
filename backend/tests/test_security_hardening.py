"""Rate limits, production config guard, CORS and security headers."""
import pytest
from fastapi import HTTPException

from app.config import Settings, get_settings
from app.utils.rate_limit import check_rate_limit, reset_local_rate_limits


@pytest.fixture
def limits_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "RATE_LIMIT_ENABLED", True)
    reset_local_rate_limits()
    yield
    reset_local_rate_limits()


def test_rate_limit_blocks_after_limit(limits_on):
    for _ in range(3):
        check_rate_limit("unit", "someone", limit=3, window_seconds=60)
    with pytest.raises(HTTPException) as exc:
        check_rate_limit("unit", "someone", limit=3, window_seconds=60)
    assert exc.value.status_code == 429 and "Retry-After" in exc.value.headers
    check_rate_limit("unit", "someone-else", limit=3, window_seconds=60)  # other identities unaffected


@pytest.mark.asyncio
async def test_login_guessing_is_throttled_per_account(client, limits_on):
    codes = []
    for _ in range(11):
        r = await client.post("/api/auth/login", json={"email": "admin@medicare.local", "password": "wrong-guess-1"})
        codes.append(r.status_code)
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


def test_production_refuses_default_secrets():
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(ENVIRONMENT="production", COOKIE_SECURE=True, _env_file=None)
    ok = Settings(
        ENVIRONMENT="production", COOKIE_SECURE=True, _env_file=None,
        JWT_SECRET_KEY="a" * 40, JWT_REFRESH_SECRET_KEY="b" * 40,
    )
    assert ok.ENVIRONMENT == "production"


def test_weak_password_rejected():
    from pydantic import ValidationError
    from app.schemas.user import UserRegister

    with pytest.raises(ValidationError):
        UserRegister(full_name="A B", email="a@example.com", phone="9876543210", password="onlyletters")


@pytest.mark.asyncio
async def test_untrusted_origin_gets_no_cors_and_headers_are_set(client):
    pre = await client.options(
        "/api/auth/me",
        headers={"Origin": "https://attacker.vercel.app", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in pre.headers

    health = await client.get("/api/health")
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    me = await client.get("/api/auth/me")
    assert me.headers["cache-control"] == "no-store"
