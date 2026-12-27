import re

PHONE_RE = re.compile(r"(?<!\d)(\+?91[-\s]?)?[6-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def mask_phone(phone: str) -> str:
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    if len(digits) <= 4:
        return "****"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def mask_address(address: dict) -> str:
    """Return a PII-safe address summary (city + pincode only, no street/house number)."""
    if not address:
        return "Unknown location"
    city = address.get("city") or ""
    pincode = address.get("pincode") or ""
    return f"{city} ({pincode})".strip()


def mask_name(name: str) -> str:
    if not name:
        return "Customer"
    parts = name.strip().split()
    if len(parts) == 1:
        return parts[0][0] + "***"
    return f"{parts[0]} {parts[-1][0]}."


def sanitize_text_for_llm(text: str) -> str:
    """Strip phone numbers and emails from text before sending to external LLM logs/prompts."""
    if not text:
        return ""
    cleaned = PHONE_RE.sub("[PHONE_REDACTED]", text)
    cleaned = EMAIL_RE.sub("[EMAIL_REDACTED]", cleaned)
    return cleaned
