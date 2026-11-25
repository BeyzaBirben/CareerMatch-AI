import unicodedata
from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum

from careermatch.contracts.identity import stable_url_identifier
from careermatch.schemas import CanonicalJob, EmploymentType, SearchFilters

QUALITY = {"full": 2, "snippet": 1, "missing": 0}
TURKEY = {"tr", "turkey", "türkiye", "turkiye"}


class FilterOutcome(StrEnum):
    MATCH = "match"
    REJECTED = "rejected"
    UNVERIFIABLE = "unverifiable"


def key(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold().replace("i\u0307", "i")


def country_key(value: str) -> str:
    normalized = key(value)
    return "tr" if normalized in TURKEY else normalized


def filter_job(
    job: CanonicalJob,
    filters: SearchFilters,
    now: datetime,
    *,
    geography: FilterOutcome | None = None,
    employment_options: tuple[EmploymentType, ...] = (),
) -> FilterOutcome:
    if now.utcoffset() is None:
        raise ValueError("An aware filter timestamp is required.")
    checks = []
    for desired, known, normalize in (
        (filters.country, job.country, country_key),
        (filters.city, job.city, key),
    ):
        if desired:
            if normalize is country_key and geography is not None:
                checks.append(
                    {FilterOutcome.MATCH: True, FilterOutcome.REJECTED: False}.get(geography)
                )
            else:
                checks.append(None if known is None else normalize(desired) == normalize(known))
    if filters.work_modes:
        checks.append(None if job.work_mode == "unknown" else job.work_mode in filters.work_modes)
    if filters.employment_types:
        if employment_options:
            checks.append(bool(set(employment_options) & set(filters.employment_types)))
        else:
            checks.append(
                None
                if job.employment_type == "unknown"
                else job.employment_type in filters.employment_types
            )
    if filters.providers:
        checks.append(job.source in filters.providers)
    if filters.max_age_days is not None:
        checks.append(
            None
            if job.posted_at is None
            else 0 <= (now - job.posted_at).total_seconds() <= filters.max_age_days * 86400
        )
    if False in checks:
        return FilterOutcome.REJECTED
    return FilterOutcome.UNVERIFIABLE if None in checks else FilterOutcome.MATCH


def deduplicate(records: Iterable[CanonicalJob]) -> tuple[tuple[CanonicalJob, ...], int]:
    ordered = sorted(
        records,
        key=lambda j: (
            -QUALITY[j.description_quality],
            -len(j.description),
            -sum(
                value is not None and value != "unknown"
                for value in (
                    j.country,
                    j.city,
                    j.location_text,
                    j.posted_at,
                    j.updated_at,
                    j.work_mode,
                    j.employment_type,
                )
            ),
            j.identity,
            j.title,
            j.description,
            str(j.url),
            j.fetched_at,
            j.company or "",
            j.country or "",
            j.city or "",
            j.location_text or "",
            j.work_mode,
            j.employment_type,
            j.source_state,
            j.language or "",
            str(j.posted_at),
            str(j.updated_at),
            j.required_skills,
            j.preferred_skills,
            str(j.years_required),
        ),
    )
    by_identity = {}
    for job in ordered:
        by_identity.setdefault(job.identity, job)
    urls = set()
    valid = []
    for job in by_identity.values():
        url_key = None
        if job.url and job.company:
            url_key = (
                stable_url_identifier(job.url),
                key(job.company),
                key(job.location_text or ""),
                country_key(job.country or ""),
                key(job.city or ""),
                job.work_mode,
                job.employment_type,
            )
        if url_key is not None and url_key in urls:
            continue
        if url_key is not None:
            urls.add(url_key)
        valid.append(job)
    return tuple(sorted(valid, key=lambda j: j.identity)), len(ordered) - len(valid)
