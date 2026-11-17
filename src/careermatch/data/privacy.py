import re
from collections import Counter
from collections.abc import Iterable

CATEGORIES = frozenset(
    {"INFORMATION-TECHNOLOGY", "BUSINESS-DEVELOPMENT", "FINANCE", "SALES", "HR", "UNKNOWN"}
)
LABELS = frozenset(
    {
        "weak_positive",
        "medium_positive",
        "strong_positive",
        "negative",
        "weak_negative",
        "strong_negative",
        "neutral",
    }
)
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_PATTERN = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")


def distribution(values: Iterable[str], allowed: frozenset[str]) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for value in values:
        normalized = value.strip()
        label = normalized if normalized in allowed else "OTHER_REDACTED"
        counter[label if normalized else "MISSING"] += 1
    return dict(sorted(counter.items()))


def pii_indicators(rows: Iterable[dict[str, str]]) -> dict[str, int | str]:
    email_rows = 0
    phone_rows = 0
    for row in rows:
        text = " ".join(value for key, value in row.items() if key != "embedding")
        email_rows += bool(EMAIL_PATTERN.search(text))
        phone_rows += bool(PHONE_PATTERN.search(text))
    return {
        "rows_with_email_like_text": email_rows,
        "rows_with_phone_like_text": phone_rows,
        "interpretation": "heuristics_only_not_an_anonymization_or_consent_check",
    }
