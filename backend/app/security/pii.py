"""Regex PII redaction and column masking."""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Any

_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD = re.compile(r"(?<![\w-])(?:\d[ -]?){13,19}(?![\w-])")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{2,4}){3,8}\b")
_SSN = re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")
_PHONE = re.compile(r"(?<![\w.:-])\+?\(?\d[\d\s().-]{7,18}\d(?![\w:-])")
PII_COLUMN_HINTS = ("email", "phone", "mobile", "ssn", "card", "iban", "passport", "birth", "dob", "address")


def luhn_ok(digits: str) -> bool:
    nums = [int(c) for c in digits][::-1]
    total = sum(n if i % 2 == 0 else (n * 2 - 9 if n * 2 > 9 else n * 2) for i, n in enumerate(nums))
    return len(nums) >= 13 and total % 10 == 0


def _iban_ok(raw: str) -> bool:
    s = raw.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    num = "".join(str(int(c, 36)) for c in s[4:] + s[:4])
    return int(num) % 97 == 1


def _card(m: re.Match[str]) -> str:
    d = re.sub(r"\D", "", m.group())
    return "[CARD]" if 13 <= len(d) <= 19 and luhn_ok(d) else m.group()


def _phone(m: re.Match[str]) -> str:
    raw = m.group()
    digits = re.sub(r"\D", "", raw)
    plausible = 9 <= len(digits) <= 15 and (raw.startswith("+") or re.search(r"[\s().-]", raw))
    return "[PHONE]" if plausible and not re.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{1,3}(\.\d{1,3}){3}", raw) else raw


def redact_text(text: str) -> str:
    text = _EMAIL.sub("[EMAIL]", text)
    text = _CARD.sub(_card, text)
    text = _IBAN.sub(lambda m: "[IBAN]" if _iban_ok(m.group()) else m.group(), text)
    text = _SSN.sub("[SSN]", text)
    return _PHONE.sub(_phone, text)


def guess_pii_columns(columns: Iterable[str]) -> list[str]:
    return [c for c in columns if any(h in c.lower() for h in PII_COLUMN_HINTS)]


def _mask_value(v: Any) -> Any:
    if v is None:
        return None
    s = str(v)
    if "@" in s:
        local, _, domain = s.partition("@")
        return f"{local[:1]}***@{domain}"
    digits = re.sub(r"\D", "", s)
    if len(digits) >= 6:
        return "*" * max(len(s) - 4, 3) + s[-4:]
    return f"{s[:1]}***" if s else s


def mask_rows(columns: Sequence[str], rows: Iterable[Sequence[Any]], pii_cols: Iterable[str]) -> list[list[Any]]:
    """Return copies of rows with values in flagged columns masked (e.g. j***@example.com)."""
    flagged = {c.lower() for c in pii_cols}
    idx = {i for i, c in enumerate(columns) if c.lower() in flagged}
    return [[_mask_value(v) if i in idx else v for i, v in enumerate(row)] for row in rows]
