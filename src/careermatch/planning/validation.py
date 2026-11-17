import re
from typing import Annotated

from pydantic import Field

from careermatch.contracts.validation import optional_text
from careermatch.planning.exceptions import PlanningError, PlanningErrorCode

Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
UUID_PATTERN = re.compile(r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$", re.IGNORECASE)
ADDRESS_WORDS = re.compile(
    r"\b(?:street|avenue|apartment|address|phone|email|sokak|sokağı|cadde|caddesi|"
    r"mahallesi|adres|telefon|doğum)\b",
    re.IGNORECASE,
)


def safe_location(value: str | None) -> str | None:
    result = optional_text(value)
    if result is None:
        return None
    if (
        len(result) > 60
        or len(result.split()) > 5
        or ADDRESS_WORDS.search(result)
        or any(not (char.isalpha() or char in " -'.’") for char in result)
    ):
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    return result


def bounded_terms(values: tuple[str, ...] | list[str] | None, maximum: int = 20) -> None:
    if values is None:
        return
    if not isinstance(values, (tuple, list)) or len(values) > maximum:
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    if any(not isinstance(value, str) or not value.strip() or len(value) > 120 for value in values):
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
