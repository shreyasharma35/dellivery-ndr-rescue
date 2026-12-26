"""Helpers to mask personally identifiable information (PII) in logs and API responses."""

import re
from typing import Any

_PHONE_KEYS = {"phone", "mobile", "contact", "customer_phone", "phone_number", "alt_phone"}
_EMAIL_KEYS = {"email", "customer_email"}
_TEXT_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_TEXT_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-]{8,14}\d)")


def mask_pii_in_text(text: str) -> str:
    """Redact raw phone numbers and emails embedded inside free-text messages."""
    if not text:
        return text
    redacted = _TEXT_EMAIL_RE.sub("[REDACTED_EMAIL]", text)

    def _replace_phone(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if len(digits) >= 10:
            return f"******{digits[-4:]}"
        return match.group(0)

    return _TEXT_PHONE_RE.sub(_replace_phone, redacted)


def mask_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if len(digits) <= 4:
        return "****"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def mask_email(value: str) -> str:
    if "@" not in value:
        return "***"
    local, domain = value.split("@", 1)
    prefix = local[:1] if local else "*"
    return f"{prefix}***@{domain}"


def mask_pii(data: Any) -> Any:
    """Recursively mask phone numbers and email addresses in dicts/lists."""
    if isinstance(data, list):
        return [mask_pii(item) for item in data]
    if isinstance(data, dict):
        masked: dict[str, Any] = {}
        for key, value in data.items():
            key_lower = key.lower()
            if isinstance(value, str) and key_lower in _PHONE_KEYS:
                masked[key] = mask_phone(value)
            elif isinstance(value, str) and key_lower in _EMAIL_KEYS:
                masked[key] = mask_email(value)
            else:
                masked[key] = mask_pii(value)
        return masked
    return data
