from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.services.tms_client import TMSClient, TMSError

IST = timezone(timedelta(hours=5, minutes=30))
ALLOWED_SLOTS = {"morning", "afternoon", "evening"}
PINCODE_RE = re.compile(r"^\d{6}$")


@dataclass
class ValidationResult:
    valid: bool
    error: Optional[str] = None
    normalized_value: Optional[str] = None


def ist_today() -> datetime:
    return datetime.now(IST)


def resolve_reattempt_date(
    *,
    day_offset: Optional[int] = None,
    preferred_date: Optional[str] = None,
    today_ist: Optional[datetime] = None,
) -> ValidationResult:
    """Validate that a re-attempt date is today..+3 days in IST and not a Sunday."""
    now = today_ist or ist_today()
    today_date = now.date()

    target_date = None
    if preferred_date:
        try:
            target_date = datetime.strptime(preferred_date.strip(), "%Y-%m-%d").date()
        except ValueError:
            return ValidationResult(valid=False, error="Invalid date format. Expected YYYY-MM-DD.")
    elif day_offset is not None:
        target_date = today_date + timedelta(days=day_offset)
    else:
        return ValidationResult(valid=False, error="Delivery date is required.")

    delta = (target_date - today_date).days
    if delta < 0 or delta > 3:
        return ValidationResult(
            valid=False,
            error="Re-attempt date must be between today and 3 days ahead (IST).",
        )

    if target_date.weekday() == 6:  # Sunday
        return ValidationResult(
            valid=False,
            error="Deliveries are not scheduled on Sundays. Please choose another day within the next 3 days.",
        )

    return ValidationResult(valid=True, normalized_value=target_date.isoformat())


def validate_slot(slot: Optional[str]) -> ValidationResult:
    if not slot:
        return ValidationResult(valid=False, error="Delivery slot (morning, afternoon, or evening) is required.")
    s = slot.strip().lower()
    if s not in ALLOWED_SLOTS:
        return ValidationResult(valid=False, error=f"Invalid slot '{slot}'. Allowed slots: morning, afternoon, evening.")
    return ValidationResult(valid=True, normalized_value=s)


def validate_pincode_serviceability(
    pincode: Optional[str],
    tms: TMSClient,
    *,
    api_key_override: Optional[str] = None,
) -> ValidationResult:
    if not pincode or not PINCODE_RE.match(pincode.strip()):
        return ValidationResult(valid=False, error="Please provide a valid 6-digit pincode.")
    pin = pincode.strip()
    try:
        res = tms.check_pincode(pin, api_key_override=api_key_override)
    except TMSError as exc:
        return ValidationResult(valid=False, error=f"Unable to verify pincode {pin} right now: {exc}")

    if not res.get("valid", False) or not res.get("serviceable", False):
        return ValidationResult(
            valid=False,
            error=f"Sorry, pincode {pin} is currently not serviceable. Please provide another serviceable 6-digit pincode.",
        )
    return ValidationResult(valid=True, normalized_value=pin)
