from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.user import (
    AuthResponse,
    TokenRefreshRequest,
    TokenResponse,
    UserLogin,
    UserProfileUpdate,
    UserRegister,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    clear_auth_cookies,
    refresh_user_tokens,
    register_user,
    set_auth_cookies,
)
from app.utils.dependencies import get_current_user
from app.utils.rate_limit import check_rate_limit, rate_limit
from app.utils.errors import server_error

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("register", limit=10, window_seconds=3600))],
)
def register(payload: UserRegister, response: Response, db: Session = Depends(get_db)):
    """Register a new patient account and return JWT tokens."""
    try:
        user, access_token, refresh_token = register_user(db, payload)
        set_auth_cookies(response, access_token, refresh_token)
        return AuthResponse(
            user=UserResponse.model_validate(user),
            access_token=access_token,
            refresh_token=refresh_token,
        )
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        raise server_error("Registration failed.", exc) from exc


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit("login-ip", limit=30, window_seconds=300))],
)
def login(payload: UserLogin, response: Response, db: Session = Depends(get_db)):
    """Authenticate user with email and password."""
    # Per-account limit: stops password guessing against one account from many IPs.
    check_rate_limit("login-account", payload.email, limit=10, window_seconds=900)
    try:
        user, access_token, refresh_token = authenticate_user(db, payload)
        set_auth_cookies(response, access_token, refresh_token)
        return AuthResponse(
            user=UserResponse.model_validate(user),
            access_token=access_token,
            refresh_token=refresh_token,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise server_error("Login failed.", exc) from exc


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit("refresh", limit=60, window_seconds=300))],
)
def refresh(
    request: Request,
    response: Response,
    payload: TokenRefreshRequest | None = None,
    db: Session = Depends(get_db),
):
    """Issue a new access token from a valid refresh token (body or httpOnly cookie)."""
    try:
        token = (payload.refresh_token if payload else None) or request.cookies.get("refresh_token")
        access_token, new_refresh_token = refresh_user_tokens(db, token)
        set_auth_cookies(response, access_token, new_refresh_token)
        return TokenResponse(access_token=access_token, refresh_token=new_refresh_token)
    except HTTPException:
        raise
    except Exception as exc:
        raise server_error("Token refresh failed.", exc) from exc


@router.post("/logout")
def logout(response: Response):
    """Clear httpOnly authentication cookies."""
    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return currently authenticated user profile."""
    return current_user


@router.put("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update profile fields for the authenticated user."""
    try:
        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if field == "sms_reminders" and value is None:
                continue  # not nullable: "null" means "leave as is"
            setattr(current_user, field, value)
        db.commit()
        db.refresh(current_user)
        return current_user
    except Exception as exc:
        db.rollback()
        raise server_error("Failed to update profile.", exc) from exc
