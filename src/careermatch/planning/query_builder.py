from typing import Any

from pydantic import ValidationError

from careermatch.planning.exceptions import PlanningError, PlanningErrorCode
from careermatch.planning.filters import normalize_filters
from careermatch.planning.models import (
    CandidateSearchProfile,
    JobSearchPlan,
    JobSearchQuery,
    PlanningLimits,
    PlanningWarning,
    PlanStatus,
    QueryType,
    RoleSource,
    SeniorityPreference,
)
from careermatch.planning.query_optimizer import optimize_queries
from careermatch.planning.role_catalog import RoleCatalog, RoleDefinition, load_role_catalog
from careermatch.planning.role_suggester import suggest_roles
from careermatch.schemas import SearchFilters
from careermatch.skills import SkillTaxonomy, load_taxonomy
from careermatch.skills.normalization import alias_pattern

SENIORITY_TITLES = {
    "en": {
        SeniorityPreference.JUNIOR: "Junior",
        SeniorityPreference.MID: "Mid-Level",
        SeniorityPreference.SENIOR: "Senior",
        SeniorityPreference.LEAD: "Lead",
        SeniorityPreference.PRINCIPAL: "Principal",
        SeniorityPreference.INTERNSHIP: "Internship",
    },
    "tr": {
        SeniorityPreference.JUNIOR: "Junior",
        SeniorityPreference.MID: "Orta Seviye",
        SeniorityPreference.SENIOR: "Kıdemli",
        SeniorityPreference.LEAD: "Lider",
        SeniorityPreference.PRINCIPAL: "Principal",
        SeniorityPreference.INTERNSHIP: "Stajyer",
    },
}
SOURCE_REASONS = {
    RoleSource.USER_SELECTION: "EXPLICIT_ROLE",
    RoleSource.FILTER_ROLE: "EXPLICIT_FILTER_ROLE",
    RoleSource.APPROVED_SUGGESTION: "APPROVED_SUGGESTION",
    RoleSource.APPROVED_KEYWORD: "APPROVED_ROLE_KEYWORD",
    RoleSource.PROFILE_PREFERENCE: "PROFILE_ROLE_PREFERENCE",
}


def controlled_phrase(
    role: RoleDefinition,
    skill_name: str | None,
    language: str,
    seniority: SeniorityPreference | None,
) -> str:
    title = role.title_for(language)
    parts = [SENIORITY_TITLES[language][seniority]] if seniority is not None else []
    if skill_name is not None:
        parts.append(skill_name)
    return " ".join((*parts, title))


def _relevance(role: RoleDefinition, skill_id: str) -> str | None:
    if skill_id in {value for group in role.core_groups for value in group.skill_ids}:
        return "CORE_SKILL_QUERY"
    if skill_id in role.supporting_skills:
        return "SUPPORTING_SKILL_QUERY"
    return None


def _reasons(
    source: RoleSource, relevance: str | None, seniority: SeniorityPreference | None
) -> tuple[str, ...]:
    return (
        SOURCE_REASONS[source],
        relevance or "BROAD_DISCOVERY",
        *(("EXPLICIT_SENIORITY",) if seniority is not None else ()),
    )


def _validate_profile(
    profile: CandidateSearchProfile,
    catalog: RoleCatalog,
    taxonomy: SkillTaxonomy,
) -> None:
    if (
        profile.taxonomy_version != taxonomy.version
        or profile.role_catalog_version != catalog.version
    ):
        raise PlanningError(PlanningErrorCode.VERSION_MISMATCH)
    known = {skill.id for skill in taxonomy.skills}
    for field in (
        profile.confirmed_skill_ids,
        profile.detected_skill_ids,
        profile.accepted_detected_skill_ids,
        profile.excluded_skill_ids,
        profile.keyword_skill_ids,
    ):
        if not set(field) <= known:
            raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
    for identifier in (*profile.profile_role_ids, *profile.rejected_role_ids):
        catalog.by_id(identifier)
    normalized, keyword_skills, keyword_roles = normalize_filters(
        profile.filters,
        catalog,
        taxonomy,
        approve_keywords=True,
    )
    selected_ids = tuple(selection.role_id for selection in profile.selected_roles)
    if any(catalog.canonical_id(value) != value for value in selected_ids):
        raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
    filter_roles = tuple(catalog.resolve(value).id for value in normalized.target_roles)
    if (
        normalized != profile.filters
        or keyword_skills != profile.keyword_skill_ids
        or keyword_roles
        or filter_roles != selected_ids
    ):
        raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)


def build_search_plan(
    search_profile: CandidateSearchProfile,
    filters: SearchFilters | None = None,
    *,
    role_catalog: RoleCatalog | None = None,
    taxonomy: SkillTaxonomy | None = None,
    limits: PlanningLimits | None = None,
) -> JobSearchPlan:
    taxonomy = taxonomy if taxonomy is not None else load_taxonomy()
    catalog = role_catalog if role_catalog is not None else load_role_catalog(taxonomy=taxonomy)
    catalog.validate_taxonomy(taxonomy)
    limits = limits if limits is not None else PlanningLimits()
    try:
        profile = CandidateSearchProfile.model_validate(search_profile)
        _validate_profile(profile, catalog, taxonomy)
        if filters is not None and SearchFilters.model_validate(filters) != profile.filters:
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    except (ValidationError, TypeError):
        raise PlanningError(PlanningErrorCode.UNSAFE_PLAN) from None
    suggestions = suggest_roles(
        tuple(dict.fromkeys((*profile.confirmed_skill_ids, *profile.detected_skill_ids))),
        catalog,
        taxonomy=taxonomy,
        max_suggestions=5,
    )
    suggestions = tuple(
        value for value in suggestions if value.role_id not in profile.rejected_role_ids
    )[: limits.max_suggestions]
    common = {
        "filters": profile.filters,
        "suggested_roles": suggestions,
        "taxonomy_version": taxonomy.version,
        "role_catalog_version": catalog.version,
    }
    if not profile.selected_roles:
        return JobSearchPlan(
            status=PlanStatus.NEEDS_ROLE_SELECTION
            if suggestions
            else PlanStatus.INSUFFICIENT_INFORMATION,
            warnings=profile.warnings,
            **common,
        )
    names = {skill.id: skill.name for skill in taxonomy.skills}
    skills = tuple(dict.fromkeys((*profile.keyword_skill_ids, *profile.approved_skill_ids)))
    queries = []
    for selection in profile.selected_roles:
        role = catalog.by_id(selection.role_id)
        queries.append(
            JobSearchQuery(
                phrase=controlled_phrase(role, None, profile.query_language, profile.seniority),
                role_id=role.id,
                priority=1,
                query_type=QueryType.BROAD,
                role_source=selection.source,
                language=profile.query_language,
                seniority=profile.seniority,
                reason_codes=_reasons(selection.source, None, profile.seniority),
            )
        )
        relevant = sorted(
            (identifier for identifier in skills if _relevance(role, identifier)),
            key=lambda identifier: _relevance(role, identifier) != "CORE_SKILL_QUERY",
        )
        for identifier in relevant:
            if alias_pattern(names[identifier]).search(role.title_for(profile.query_language)):
                continue
            phrase = controlled_phrase(
                role, names[identifier], profile.query_language, profile.seniority
            )
            if len(phrase) > limits.max_phrase_characters:
                continue
            queries.append(
                JobSearchQuery(
                    phrase=phrase,
                    role_id=role.id,
                    approved_skill_ids=(identifier,),
                    approved_skill_keywords=(names[identifier],),
                    priority=1,
                    query_type=QueryType.SKILL_SPECIFIC,
                    role_source=selection.source,
                    language=profile.query_language,
                    seniority=profile.seniority,
                    reason_codes=_reasons(
                        selection.source, _relevance(role, identifier), profile.seniority
                    ),
                )
            )
            break
    queries = [query for query in queries if len(query.phrase) <= limits.max_phrase_characters]
    optimized = optimize_queries(tuple(queries), catalog, limits)
    if not optimized:
        raise PlanningError(PlanningErrorCode.INVALID_LIMITS)
    warnings = list(profile.warnings)
    if len(queries) > len(optimized):
        warnings.append(PlanningWarning.QUERY_LIMIT_REACHED)
    return JobSearchPlan(
        status=PlanStatus.READY,
        queries=optimized,
        warnings=tuple(dict.fromkeys(warnings)),
        **common,
    )


def discovery_payload(
    plan: JobSearchPlan,
    *,
    role_catalog: RoleCatalog | None = None,
    taxonomy: SkillTaxonomy | None = None,
) -> dict[str, Any]:
    taxonomy = taxonomy if taxonomy is not None else load_taxonomy()
    catalog = role_catalog if role_catalog is not None else load_role_catalog(taxonomy=taxonomy)
    catalog.validate_taxonomy(taxonomy)
    try:
        plan = JobSearchPlan.model_validate(plan)
        if plan.status != PlanStatus.READY:
            raise PlanningError(PlanningErrorCode.PLAN_NOT_READY)
        if (
            plan.taxonomy_version != taxonomy.version
            or plan.role_catalog_version != catalog.version
        ):
            raise PlanningError(PlanningErrorCode.VERSION_MISMATCH)
        filters, _, role_keywords = normalize_filters(
            plan.filters,
            catalog,
            taxonomy,
            approve_keywords=True,
        )
        if filters != plan.filters or role_keywords:
            raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
        allowed_roles = {catalog.resolve(value).id for value in filters.target_roles}
        names = {skill.id: skill.name for skill in taxonomy.skills}
        for query in plan.queries:
            role = catalog.by_id(query.role_id)
            identifier = query.approved_skill_ids[0] if query.approved_skill_ids else None
            skill_name = names[identifier] if identifier is not None else None
            expected_keywords = (skill_name,) if skill_name else ()
            relevance = _relevance(role, identifier) if identifier is not None else None
            if (
                role.id not in allowed_roles
                or catalog.canonical_id(role.id) != role.id
                or query.approved_skill_keywords != expected_keywords
                or (identifier is not None and relevance is None)
                or query.phrase
                != controlled_phrase(role, skill_name, query.language, query.seniority)
                or query.reason_codes != _reasons(query.role_source, relevance, query.seniority)
            ):
                raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
        return {
            "queries": [query.model_dump(mode="json") for query in plan.queries],
            "filters": filters.model_dump(mode="json"),
        }
    except PlanningError:
        raise
    except (ValueError, TypeError, KeyError):
        raise PlanningError(PlanningErrorCode.UNSAFE_PLAN) from None
