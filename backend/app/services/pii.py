"""Redaction of personal / sensitive data from free text before it is sent to an external LLM.

Structured fields that are not needed (customer email, phone, internal user details) are never
put into the LLM context at all (see customer_context.py). This module covers the free-text
fields that *are* sent - activity titles/descriptions and the rep's own questions - where a
user may have typed contact details or secrets.
"""

import re

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Candidate phone numbers: optional +, digits with common separators. Filtered by digit count below.
_PHONE_RE = re.compile(r"(?<![\w$])\+?\(?\d[\d\s().-]{5,}\d(?!\w)")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# "password: hunter2", "api_key=sk-...", "token - abc123"
_SECRET_RE = re.compile(r"(?i)\b(password|passwd|pwd|passcode|pin|api[_ -]?key|secret|token)\b(\s*[:=\-]\s*|\s+is\s+)\S+")
_ANTHROPIC_KEY_RE = re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}")
# 13-19 digit card-like numbers (spaces/dashes allowed)
_CARD_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def _phone_sub(match: re.Match) -> str:
    text = match.group(0)
    digits = sum(ch.isdigit() for ch in text)
    if _ISO_DATE_RE.match(text.strip()) or digits < 7 or digits > 15:
        return text
    # Require either a leading +, separators, or a long digit run to look like a phone number
    if text.startswith("+") or digits >= 9 or re.search(r"[\s().-]", text):
        return "[phone]"
    return text


def redact(text: str | None) -> str | None:
    if not text:
        return text
    text = _ANTHROPIC_KEY_RE.sub("[secret]", text)
    text = _SECRET_RE.sub(lambda m: f"{m.group(1)}: [redacted]", text)
    text = _EMAIL_RE.sub("[email]", text)
    text = _CARD_RE.sub("[number]", text)
    text = _PHONE_RE.sub(_phone_sub, text)
    return text
