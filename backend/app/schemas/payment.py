from datetime import datetime
import re
from pydantic import BaseModel, ConfigDict, Field, field_validator


def passes_luhn(card_number: str) -> bool:
    """Validate card number using the Luhn checksum algorithm."""
    digits = [int(d) for d in card_number]
    checksum = 0
    reverse_digits = digits[::-1]
    for idx, digit in enumerate(reverse_digits):
        if idx % 2 == 1:
            doubled = digit * 2
            checksum += doubled - 9 if doubled > 9 else doubled
        else:
            checksum += digit
    return checksum % 10 == 0


class PaymentCreate(BaseModel):
    """Create sandbox payment order."""

    appointment_id: int = Field(..., gt=0)
    payment_method: str = Field(default="card", max_length=50)
    card_number: str | None = None
    expiry: str | None = None
    cvv: str | None = None

    @field_validator("card_number")
    @classmethod
    def validate_card_number(cls, v: str | None) -> str | None:
        if v is None:
            return v
        digits = re.sub(r"\s+", "", v)
        if not digits.isdigit() or not (13 <= len(digits) <= 19):
            raise ValueError("Card number must be 13 to 19 digits.")
        if not passes_luhn(digits):
            raise ValueError("Invalid card number (Luhn check failed).")
        return digits

    @field_validator("expiry")
    @classmethod
    def validate_expiry(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.match(r"^(0[1-9]|1[0-2])\/\d{2}$", v.strip()):
            raise ValueError("Expiry must be in MM/YY format.")
        return v.strip()

    @field_validator("cvv")
    @classmethod
    def validate_cvv(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.match(r"^\d{3,4}$", v.strip()):
            raise ValueError("CVV must be 3 or 4 digits.")
        return v.strip()


class PaymentVerify(BaseModel):
    """Verify Razorpay or sandbox payment and confirm the appointment."""

    payment_id: int | None = None
    transaction_id: str | None = None
    appointment_id: int | None = None
    razorpay_order_id: str | None = None
    razorpay_payment_id: str | None = None
    razorpay_signature: str | None = None


class PaymentResponse(BaseModel):
    """Serialized payment transaction."""

    id: int
    appointment_id: int
    amount: int
    status: str
    transaction_id: str
    payment_method: str
    created_at: datetime
    doctor_name: str | None = None
    specialty: str | None = None
    appointment_date: str | None = None
    razorpay_order_id: str | None = None
    razorpay_key_id: str | None = None
    amount_paise: int | None = None
    currency: str = "INR"

    model_config = ConfigDict(from_attributes=True)
