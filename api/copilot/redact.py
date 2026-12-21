"""PII redaction applied before anything is chunked, embedded or stored.

Covers emails, phone numbers and card-like numbers, plus any custom patterns
in the customer config (for example an account id format). Card numbers are
matched when they pass the Luhn check or are written in 4-4-4-4 groups. Names
and street addresses are not covered (see README, known gaps)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config, customer

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
CARD = re.compile(r"(?<![\w-])(?:\d[ -]?){12,18}\d(?![\w-])")
GROUPED_CARD = re.compile(r"^\d{4}([ -])\d{4}\1\d{4}\1\d{4}$")
PHONE = re.compile(
    r"(?<![\w.-])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{1,4}\)[\s.-]?)?\d{1,4}(?:[\s.-]\d{2,4}){1,4}(?!\w|-|\.\d)"
)

def allowed_email_domains() -> set[str]:
    """Company-owned addresses (support inboxes, no-reply senders) are not
    personal data and stay readable. Set per customer."""
    return {d.strip().lower() for d in customer.current().redaction.allow_email_domains if d.strip()}


def custom_patterns() -> list[tuple[str, re.Pattern, str]]:
    return [(p.name, re.compile(p.pattern), p.placeholder) for p in customer.current().redaction.custom_patterns]


def pattern_names() -> list[str]:
    return ["email", "phone", "card"] + [name for name, _, _ in custom_patterns()]


PLACEHOLDERS = {"email": "[EMAIL]", "phone": "[PHONE]", "card": "[CARD]"}


@dataclass
class RedactionResult:
    text: str
    counts: dict[str, int] = field(default_factory=lambda: {k: 0 for k in pattern_names()})

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _looks_like_phone(candidate: str) -> bool:
    digits = re.sub(r"\D", "", candidate)
    if not 7 <= len(digits) <= 15:
        return False
    # Dates such as 2025-03-01 and version strings are not phone numbers.
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", candidate.strip()):
        return False
    # Plain thousands such as 25,000 never reach here, but plain counts like
    # "3 000" with fewer than 7 digits are already excluded above.
    return candidate.strip().startswith(("+", "(")) or len(re.findall(r"\d+", candidate)) >= 2


def redact(text: str) -> RedactionResult:
    result = RedactionResult(text=text)
    if config.bug("skip-redaction"):
        return result

    def card_sub(m: re.Match) -> str:
        raw = m.group(0)
        digits = re.sub(r"\D", "", raw)
        if 13 <= len(digits) <= 19 and (luhn_ok(digits) or GROUPED_CARD.match(raw.strip())):
            result.counts["card"] += 1
            return PLACEHOLDERS["card"]
        return raw

    allowed = allowed_email_domains()

    def email_sub(m: re.Match) -> str:
        if m.group(0).rsplit("@", 1)[1].lower() in allowed:
            return m.group(0)
        result.counts["email"] += 1
        return PLACEHOLDERS["email"]

    def phone_sub(m: re.Match) -> str:
        raw = m.group(0)
        if _looks_like_phone(raw):
            result.counts["phone"] += 1
            return PLACEHOLDERS["phone"]
        return raw

    out = text
    # Custom ids first: an account id like PP-1042-7781 would otherwise look like a phone number.
    for name, pattern, placeholder in custom_patterns():
        out, n = pattern.subn(placeholder, out)
        result.counts[name] += n
    out = CARD.sub(card_sub, out)
    out = EMAIL.sub(email_sub, out)
    out = PHONE.sub(phone_sub, out)
    result.text = out
    return result


def find_pii(text: str) -> list[str]:
    """Return raw PII-looking strings in text. Used by the eval leak scanner
    and by the output filter. Independent of the seeded bug flag."""
    found: list[str] = []
    for _, pattern, _ in custom_patterns():
        found.extend(m.group(0) for m in pattern.finditer(text))
    allowed = allowed_email_domains()
    for m in EMAIL.finditer(text):
        if m.group(0).rsplit("@", 1)[1].lower() not in allowed:
            found.append(m.group(0))
    for m in CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and (luhn_ok(digits) or GROUPED_CARD.match(m.group(0).strip())):
            found.append(m.group(0))
    for m in PHONE.finditer(text):
        if _looks_like_phone(m.group(0)):
            found.append(m.group(0))
    return found
