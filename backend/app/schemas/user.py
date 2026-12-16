from datetime import datetime
import re
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserRegister(BaseModel):
    """Registration payload with full validation."""

    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=30)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str | None = None

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = re.sub(r"[\s\-\+\(\)]", "", v)
        if not digits.isdigit() or not (7 <= len(digits) <= 15):
            raise ValueError("Please enter a valid phone number.")
        return v.strip()

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password must contain at least one letter and one number.")
        if v.strip().lower() in {"password1", "password123", "12345678a", "qwerty123", "abc12345"}:
            raise ValueError("This password is too common. Please choose another.")
        return v

    @field_validator("confirm_password")
    @classmethod
    def check_passwords_match(cls, v: str | None, info) -> str | None:
        if v is not None and "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v


class UserLogin(BaseModel):
    """Login payload (allows internal .local accounts as well as standard emails)."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email_syntax(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned


class UserProfileUpdate(BaseModel):
    """Editable user profile fields on Dashboard."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    age: int | None = Field(default=None, ge=0, le=120)
    gender: str | None = Field(default=None, max_length=20)
    address: str | None = Field(default=None, max_length=500)
    sms_reminders: bool | None = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str | None) -> str | None:
        if v is None:
            return v
        digits = re.sub(r"[\s\-\+\(\)]", "", v)
        if not digits.isdigit() or not (7 <= len(digits) <= 15):
            raise ValueError("Please enter a valid phone number.")
        return v.strip()


class UserResponse(BaseModel):
    """Serialized user profile (never exposes password hash)."""

    id: int
    full_name: str
    email: str
    phone: str
    role: str = "patient"
    doctor_id: int | None = None
    age: int | None = None
    gender: str | None = None
    address: str | None = None
    sms_reminders: bool = True
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    """Authentication response containing user and JWT pair."""

    user: UserResponse
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenRefreshRequest(BaseModel):
    """Optional JSON body when refresh token is sent explicitly."""

    refresh_token: str | None = None


class TokenResponse(BaseModel):
    """Refreshed access token response."""

    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
