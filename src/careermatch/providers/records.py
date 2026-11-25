import re
from collections.abc import Iterator
from datetime import datetime
from typing import Any

from careermatch.providers.config import Board
from careermatch.providers.normalization import (
    EMPLOYMENT,
    WORK_MODES,
    description,
    optional_string,
    posting_url,
    sanitize,
    timestamp,
)
from careermatch.schemas import CanonicalJob, EmploymentType, SourceState, WorkMode


def field_text(record: dict, text: str | None, html: str | None) -> tuple[str, bool]:
    for key, markup in ((text, False), (html, True)):
        if key is None:
            continue
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            cleaned, partial = sanitize(value, html=markup)
            if cleaned or partial:
                return cleaned, partial
    return "", False


def lever_sections(record: dict, opening: tuple[str, bool]) -> Iterator[tuple[str, bool]]:
    yield opening
    lists = record.get("lists")
    if isinstance(lists, list):
        for section in lists[:100]:
            if not isinstance(section, dict):
                continue
            heading, truncated = field_text(section, "text", None)
            content, clipped = field_text(section, None, "content")
            if content:
                yield "\n".join(filter(None, (heading, content))), clipped or truncated
        if len(lists) > 100:
            yield "", True
    yield field_text(record, "additionalPlain", "additional")


def record_id(record: Any, provider: str) -> str:
    if not isinstance(record, dict):
        raise ValueError("Expected a posting object.")
    value = record.get("id")
    if provider == "greenhouse" and type(value) is int and 0 < value < 10**30:
        return str(value)
    if (
        provider == "lever"
        and isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9_-]{1,120}", value)
    ):
        return value
    raise ValueError("Invalid posting identity.")


def normalize_record(
    board: Board,
    record: dict,
    fetched_at: datetime,
    state: SourceState,
    cap: int,
) -> tuple[CanonicalJob, tuple[str, ...]]:
    identifier = record_id(record, board.provider)
    warnings = []
    fields: dict[str, Any] = {}
    if board.provider == "lever":
        title = optional_string(record.get("text"))
        url = posting_url(record.get("hostedUrl"))
        opening = field_text(record, "descriptionPlain", "description")
        fragments = []
        if not opening[0]:
            fragments = [
                opening,
                field_text(record, "openingPlain", "opening"),
                field_text(record, "descriptionBodyPlain", "descriptionBody"),
            ]
        sections = (
            lever_sections(record, opening)
            if not fragments
            else (*fragments, *lever_sections(record, ("", False)))
        )
        content, quality = description(sections, cap, fragment=not opening[0])
        categories = record.get("categories")
        categories = categories if isinstance(categories, dict) else {}
        locations = categories.get("allLocations")
        locations = locations[:32] if isinstance(locations, list) else []
        values = (categories.get("location"), *locations)
        fields["location_text"] = (
            " / ".join(
                dict.fromkeys(loc for value in values if (loc := optional_string(value, 150)))
            )
            or None
        )
        country = optional_string(record.get("country"), 16)
        fields["country"] = (
            country.upper() if country and re.fullmatch(r"[A-Za-z]{2}", country) else None
        )
        fields["work_mode"] = WORK_MODES.get(
            (optional_string(record.get("workplaceType"), 32) or "").lower(), WorkMode.UNKNOWN
        )
        fields["employment_type"] = EMPLOYMENT.get(
            (optional_string(categories.get("commitment"), 64) or "").lower(),
            EmploymentType.UNKNOWN,
        )
    else:
        title = optional_string(record.get("title"))
        url = posting_url(record.get("absolute_url"))
        content, quality = description([field_text(record, None, "content")], cap)
        location = record.get("location")
        if isinstance(location, dict):
            fields["location_text"] = optional_string(location.get("name"))
        updated = record.get("updated_at")
        fields["updated_at"] = timestamp(updated)
        if updated is not None and fields["updated_at"] is None:
            warnings.append("INVALID_UPDATE_TIMESTAMP")
        language = record.get("language")
        if isinstance(language, str) and re.fullmatch(
            r"[A-Za-z]{2,3}(?:[-_][A-Za-z]{2})?", language
        ):
            fields["language"] = language
    if not title:
        raise ValueError("Missing posting title.")
    return CanonicalJob(
        source=board.provider,
        external_id=f"{board.instance or 'board'}:{board.slug}:{identifier}",
        title=title,
        company=board.company,
        url=url,
        description=content,
        description_quality=quality,
        fetched_at=fetched_at,
        source_state=state,
        **fields,
    ), tuple(warnings)
