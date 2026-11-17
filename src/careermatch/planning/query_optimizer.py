from careermatch.planning.models import JobSearchQuery, PlanningLimits, QueryType
from careermatch.planning.role_catalog import RoleCatalog


def optimize_queries(
    queries: tuple[JobSearchQuery, ...],
    catalog: RoleCatalog,
    limits: PlanningLimits,
) -> tuple[JobSearchQuery, ...]:
    unique = {}
    role_order = {}
    for query in queries:
        identifier = catalog.canonical_id(query.role_id)
        role_order.setdefault(identifier, len(role_order))
        key = (
            identifier,
            query.query_type,
            query.approved_skill_ids,
            query.language,
            query.seniority,
        )
        unique.setdefault(key, query)
    broad = [query for query in unique.values() if query.query_type == QueryType.BROAD]
    specific = [query for query in unique.values() if query.query_type == QueryType.SKILL_SPECIFIC]
    selected = broad[: limits.max_queries]
    selected.extend(specific[: limits.max_queries - len(selected)])
    selected.sort(
        key=lambda query: (
            role_order[catalog.canonical_id(query.role_id)],
            query.query_type == QueryType.BROAD,
        )
    )
    return tuple(
        JobSearchQuery.model_validate({**query.model_dump(), "priority": index})
        for index, query in enumerate(selected, 1)
    )
