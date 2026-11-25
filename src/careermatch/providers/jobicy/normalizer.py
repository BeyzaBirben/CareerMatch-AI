import math
import re
from datetime import datetime, timedelta

from careermatch.providers.jobicy.config import FeedQuery
from careermatch.providers.jobicy.models import FeedListing, IncomingJob, ListingMetadata, Salary
from careermatch.providers.normalization import (
    EMPLOYMENT,
    description,
    optional_string,
    posting_url,
    sanitize,
    timestamp,
)
from careermatch.schemas import CanonicalJob, EmploymentType, SourceState, WorkMode

CURRENCIES = {
    "USD",
    "EUR",
    "GBP",
    "TRY",
    "CAD",
    "AUD",
    "NZD",
    "JPY",
    "CHF",
    "INR",
    "PLN",
    "MXN",
    "BRL",
    "SGD",
    "AED",
    "SEK",
    "NOK",
    "DKK",
    "ZAR",
    "CZK",
    "HUF",
    "RON",
    "COP",
    "ARS",
    "PHP",
    "HKD",
    "THB",
    "IDR",
    "ILS",
    "KRW",
    "CNY",
    "BGN",
}
PERIODS = {"hourly", "daily", "weekly", "monthly", "yearly"}
CONTRADICTORY_WORK = re.compile(r"\b(?:hybrid|on[- ]?site|in[- ]office)\b", re.I)
WORK_LINE = re.compile(
    r"(?im)^\s*(?:work(?:place| arrangement| location| mode| model)|working model|"
    r"location|çalışma (?:modeli|şekli))\s*:\s*(?:hybrid|on[- ]?site|in[- ]office|hibrit)\b"
)


def labels(values: list[str] | None) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value for item in values or [] if (value := optional_string(item))))


def salary_metadata(raw: dict, warnings: list[str]) -> Salary | None:
    fields = ("salaryMin", "salaryMax", "salaryCurrency", "salaryPeriod")
    if not any(raw.get(field) is not None for field in fields):
        return None
    amounts: list[float | None] = []
    for field in fields[:2]:
        value = raw.get(field)
        if value is not None and (
            type(value) not in (int, float) or not 0 <= value <= 10**15 or not math.isfinite(value)
        ):
            warnings.append("INVALID_SALARY_AMOUNT")
            value = None
        amounts.append(value)
    low, high = amounts
    if low is not None and high is not None and low > high:
        warnings.append("INVALID_SALARY_RANGE")
        low = high = None
    currency = optional_string(raw.get("salaryCurrency"), 16)
    period = optional_string(raw.get("salaryPeriod"), 16)
    if currency and currency.upper() not in CURRENCIES:
        warnings.append("UNKNOWN_SALARY_CURRENCY")
        currency = None
    if period and period.lower() not in PERIODS:
        warnings.append("UNKNOWN_SALARY_PERIOD")
        period = None
    if all(value is None for value in (low, high, currency, period)):
        return None
    return Salary(
        minimum=low,
        maximum=high,
        currency=currency.upper() if currency else None,
        period=period.lower() if period else None,
    )


def normalize_jobicy(
    raw: dict,
    query: FeedQuery,
    fetched_at: datetime,
    source_state: SourceState,
    cap: int,
) -> FeedListing:
    row = IncomingJob.model_validate(raw)
    url = posting_url(row.url)
    if (
        url.host != "jobicy.com"
        or url.port not in (None, 443)
        or not re.fullmatch(
            r"/jobs/[A-Za-z0-9][A-Za-z0-9_-]{0,400}/?",
            url.path or "",
        )
    ):
        raise ValueError("Invalid Jobicy listing URL.")
    title = optional_string(row.jobTitle)
    if not title:
        raise ValueError("Missing Jobicy title.")
    full = sanitize(row.jobDescription or "")
    fallback = not full[0]
    text, quality = description(
        [sanitize(row.jobExcerpt or "")] if fallback else [full],
        cap,
        fragment=fallback,
    )
    notices: list[str] = []
    full_text = full[0] if full[0] else text
    work_mode = WorkMode.REMOTE
    if CONTRADICTORY_WORK.search(title) or WORK_LINE.search(full_text):
        work_mode = WorkMode.UNKNOWN
        notices.append("CONTRADICTORY_WORK_MODE")
    types = labels(row.jobType)
    known = tuple(dict.fromkeys(EMPLOYMENT[t.lower()] for t in types if t.lower() in EMPLOYMENT))
    employment = (
        known[0]
        if len(known) == 1 and all(t.lower() in EMPLOYMENT for t in types)
        else EmploymentType.UNKNOWN
    )
    posted_at = timestamp(row.pubDate)
    if row.pubDate and (
        posted_at is None or posted_at.year < 2000 or posted_at > fetched_at + timedelta(minutes=5)
    ):
        notices.append("INVALID_PUBLICATION_TIMESTAMP")
        posted_at = None
    meta = ListingMetadata(
        geography=optional_string(row.jobGeo),
        industries=labels(row.jobIndustry),
        employment_labels=types,
        employment_types=known,
        seniority=optional_string(row.jobLevel),
        salary=salary_metadata(raw, notices),
    )
    return FeedListing(
        job=CanonicalJob(
            source="jobicy",
            external_id=row.id,
            title=title,
            company=optional_string(row.companyName),
            url=url,
            description=text,
            description_quality=quality,
            work_mode=work_mode,
            employment_type=employment,
            posted_at=posted_at,
            fetched_at=fetched_at,
            source_state=source_state,
        ),
        metadata=meta,
        queries=(query,),
        warnings=tuple(dict.fromkeys(notices)),
    )
