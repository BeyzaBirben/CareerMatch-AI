from dataclasses import dataclass
from datetime import datetime, timedelta

from careermatch.storage.database import stamp


@dataclass(frozen=True)
class Freshness:
    status: str | None
    verification: str
    checked: datetime | None
    deadline: datetime | None
    age_seconds: float | None
    fresh_active: bool
    latest_attempt: str | None


def assess(
    status: str | None, checked: str | None, attempt: str | None, now: datetime, ttl: int
) -> Freshness:
    stamp(now)
    try:
        moment = datetime.fromisoformat(checked) if checked else None
        age = (now - moment).total_seconds() if moment else None
        deadline = moment + timedelta(seconds=ttl) if moment else None
    except (TypeError, ValueError, OverflowError):
        moment = deadline = age = None
    if age is None:
        state = "verification_failed" if attempt == "failed" or checked else "never_checked"
    elif age < 0:
        state = "invalid_timestamp"
    else:
        state = "fresh" if age < ttl else "stale"
    return Freshness(
        status, state, moment, deadline, age, state == "fresh" and status == "active", attempt
    )
