from __future__ import annotations

import re


EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[- ]?)?(?:\d{2,4}[- ]?){2,4}\d{2,4}\b")
TW_ID_RE = re.compile(r"\b[A-Z][12]\d{8}\b", re.IGNORECASE)


def scrub_free_text(text: str) -> str:
    text = EMAIL_RE.sub("[redacted-email]", text)
    text = PHONE_RE.sub("[redacted-phone]", text)
    text = TW_ID_RE.sub("[redacted-id]", text)
    return text.strip()
