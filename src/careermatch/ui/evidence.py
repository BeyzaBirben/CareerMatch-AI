from collections import Counter

from pydantic import TypeAdapter

from careermatch.contracts.validation import ApplicationUrl
from careermatch.services import RecommendationService
from careermatch.services.models import RecommendationItem
from careermatch.services.pool import Pool, read_pool
from careermatch.ui.session import Workflow


def original_url(value: str) -> str | None:
    try:
        url = TypeAdapter(ApplicationUrl).validate_python(value)
    except ValueError:
        return None
    if (
        url.scheme == "https"
        and url.host == "jobicy.com"
        and url.port in (None, 443)
        and url.path
        and url.path.startswith("/jobs/")
        and not url.query
        and not url.fragment
    ):
        return str(url)
    return None


def requirement_labels(item: RecommendationItem, key: str) -> set[str]:
    names = set(getattr(item.skills, key))
    if key.startswith("matched_") and names and item.skills.satisfied_alternatives:
        category = key.removeprefix("matched_")
        return {
            " / ".join(unit.skills)
            for unit in item.requirements.units
            if unit.category == category and names.intersection(unit.skills)
        }
    return names


def gaps(items):
    counts = {
        key: Counter()
        for key in (
            "matched_required",
            "matched_preferred",
            "missing_required",
            "missing_preferred",
        )
    }
    assessed = 0
    for item in items:
        if item.skills.required is None and item.skills.preferred is None:
            continue
        assessed += 1
        for key, tally in counts.items():
            tally.update(requirement_labels(item, key))
    return assessed, counts


def current_pool(flow: Workflow, service: RecommendationService) -> Pool | None:
    if flow.expired or flow.result is None or flow.result.plan is None:
        return None
    now = service.repo.now()
    if any(item.fresh_until <= now for item in flow.result.recommendations):
        return None
    latest = read_pool(service.repo, flow.result.plan.filters, service.config.pool_budget, {})
    if latest.summary.selected_fingerprint != flow.result.pool.selected_fingerprint:
        return None
    return latest
