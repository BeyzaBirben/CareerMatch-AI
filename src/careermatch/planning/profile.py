from pydantic import ValidationError

from careermatch.planning.exceptions import PlanningError, PlanningErrorCode
from careermatch.planning.filters import normalize_filters
from careermatch.planning.models import (
    CandidateSearchProfile,
    PlanningLimits,
    PlanningWarning,
    RoleSelection,
    RoleSource,
    SearchPreferences,
)
from careermatch.planning.role_catalog import RoleCatalog, load_role_catalog, resolve_skill
from careermatch.planning.role_suggester import suggest_roles
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.skills import SkillExtractionError, SkillNormalizer, SkillTaxonomy, load_taxonomy


def prepare_search_profile(
    candidate: CandidateProfile,
    preferences: SearchPreferences | None = None,
    *,
    filters: SearchFilters | None = None,
    role_catalog: RoleCatalog | None = None,
    taxonomy: SkillTaxonomy | None = None,
    limits: PlanningLimits | None = None,
) -> CandidateSearchProfile:
    try:
        candidate = CandidateProfile.model_validate(candidate)
    except (ValueError, TypeError):
        raise PlanningError(PlanningErrorCode.INVALID_CANDIDATE) from None
    taxonomy = taxonomy if taxonomy is not None else load_taxonomy()
    catalog = role_catalog if role_catalog is not None else load_role_catalog(taxonomy=taxonomy)
    catalog.validate_taxonomy(taxonomy)
    limits = limits if limits is not None else PlanningLimits()
    try:
        return _prepare(
            candidate,
            preferences if preferences is not None else SearchPreferences(),
            filters,
            catalog,
            taxonomy,
            limits,
        )
    except (ValidationError, SkillExtractionError, TypeError):
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES) from None


def _prepare(
    candidate: CandidateProfile,
    preferences: SearchPreferences,
    filters: SearchFilters | None,
    catalog: RoleCatalog,
    taxonomy: SkillTaxonomy,
    limits: PlanningLimits,
) -> CandidateSearchProfile:
    preferences = SearchPreferences.model_validate(preferences)
    if filters is not None and preferences.filters is not None and filters != preferences.filters:
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    raw_filters = filters if filters is not None else preferences.filters
    raw_filters = (
        SearchFilters.model_validate(raw_filters) if raw_filters is not None else SearchFilters()
    )
    sanitized, keyword_skills, keyword_roles = normalize_filters(
        raw_filters,
        catalog,
        taxonomy,
        approve_keywords=preferences.approve_keywords,
    )
    warnings = [PlanningWarning.PROVIDER_CAPABILITIES_UNVERIFIED]
    if raw_filters.keywords and not preferences.approve_keywords:
        warnings.append(PlanningWarning.KEYWORDS_REQUIRE_APPROVAL)
    normalizer = SkillNormalizer(taxonomy)

    def normalize(
        values: tuple[str, ...], warning: PlanningWarning | None = None
    ) -> tuple[str, ...]:
        result = []
        for value in values:
            try:
                result.append(resolve_skill(value, taxonomy, normalizer))
            except SkillExtractionError:
                if warning is None:
                    raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES) from None
                warnings.append(warning)
        return tuple(dict.fromkeys(result))

    excluded = normalize(preferences.excluded_skills)
    added = normalize(preferences.additional_confirmed_skills)
    if set(excluded) & (set(added) | set(keyword_skills)):
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    confirmed = normalize(candidate.confirmed_skills, PlanningWarning.UNKNOWN_CONFIRMED_SKILL)
    detected = normalize(candidate.detected_skills, PlanningWarning.UNKNOWN_DETECTED_SKILL)
    confirmed = tuple(
        value for value in dict.fromkeys((*confirmed, *added)) if value not in excluded
    )
    detected = tuple(value for value in detected if value not in excluded)
    if preferences.accepted_detected_skills is not None:
        accepted = normalize(preferences.accepted_detected_skills)
        if not set(accepted) <= set(detected):
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    else:
        accepted = detected if preferences.use_detected_skills else ()
    if set(detected) - set(accepted):
        warnings.append(PlanningWarning.DETECTED_SKILLS_REQUIRE_APPROVAL)
    rejected = tuple(
        dict.fromkeys(catalog.resolve(value).id for value in preferences.rejected_roles)
    )
    profile_roles = []
    for value in candidate.target_roles:
        try:
            profile_roles.append(catalog.resolve(value).id)
        except PlanningError:
            warnings.append(PlanningWarning.UNKNOWN_PROFILE_ROLE)
    selected = {}
    for values, source in (
        (preferences.selected_roles, RoleSource.USER_SELECTION),
        (sanitized.target_roles, RoleSource.FILTER_ROLE),
        (keyword_roles, RoleSource.APPROVED_KEYWORD),
    ):
        for value in values:
            identifier = catalog.resolve(value).id
            if identifier in rejected:
                raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
            selected.setdefault(identifier, RoleSelection(role_id=identifier, source=source))
    if not selected:
        for identifier in profile_roles:
            if identifier not in rejected:
                selected.setdefault(
                    identifier,
                    RoleSelection(
                        role_id=identifier,
                        source=RoleSource.PROFILE_PREFERENCE,
                    ),
                )
    suggestions = suggest_roles(
        tuple(dict.fromkeys((*confirmed, *detected))),
        catalog,
        taxonomy=taxonomy,
        max_suggestions=5,
    )
    suggestions = tuple(value for value in suggestions if value.role_id not in rejected)
    signals = set((*confirmed, *detected))
    if any(
        not all(signals & set(group.skill_ids) for group in catalog.by_id(identifier).core_groups)
        for identifier in selected
    ):
        warnings.append(PlanningWarning.SELECTED_ROLE_NOT_SUGGESTED)
    if not selected:
        warnings.append(PlanningWarning.ROLE_SELECTION_REQUIRED)
    if not confirmed and not accepted and not keyword_skills:
        warnings.append(PlanningWarning.NO_APPROVED_SKILLS)
    effective_filters = SearchFilters(
        **{
            **sanitized.model_dump(),
            "target_roles": tuple(catalog.by_id(identifier).title for identifier in selected),
        }
    )
    return CandidateSearchProfile(
        profile_id=candidate.profile_id,
        confirmed_skill_ids=confirmed,
        detected_skill_ids=detected,
        accepted_detected_skill_ids=accepted,
        excluded_skill_ids=excluded,
        keyword_skill_ids=keyword_skills,
        selected_roles=tuple(selected.values()),
        profile_role_ids=tuple(dict.fromkeys(profile_roles)),
        rejected_role_ids=rejected,
        suggested_roles=suggestions[: limits.max_suggestions],
        years_experience=candidate.years_experience,
        filters=effective_filters,
        query_language=preferences.query_language,
        seniority=preferences.seniority,
        taxonomy_version=taxonomy.version,
        role_catalog_version=catalog.version,
        warnings=tuple(dict.fromkeys(warnings)),
    )


def approve_roles(
    search_profile: CandidateSearchProfile,
    roles: tuple[str, ...] | list[str],
    *,
    role_catalog: RoleCatalog | None = None,
    taxonomy: SkillTaxonomy | None = None,
) -> CandidateSearchProfile:
    search_profile = CandidateSearchProfile.model_validate(search_profile)
    taxonomy = taxonomy if taxonomy is not None else load_taxonomy()
    catalog = role_catalog if role_catalog is not None else load_role_catalog(taxonomy=taxonomy)
    catalog.validate_taxonomy(taxonomy)
    from careermatch.planning.validation import bounded_terms

    bounded_terms(roles)
    if not roles:
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    suggested = {value.role_id for value in search_profile.suggested_roles}
    selected = {value.role_id: value for value in search_profile.selected_roles}
    for value in roles:
        identifier = catalog.resolve(value).id
        if identifier not in suggested or identifier in search_profile.rejected_role_ids:
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
        selected.setdefault(
            identifier,
            RoleSelection(
                role_id=identifier,
                source=RoleSource.APPROVED_SUGGESTION,
            ),
        )
    values = {name: getattr(search_profile, name) for name in CandidateSearchProfile.model_fields}
    values["selected_roles"] = tuple(selected.values())
    values["filters"] = SearchFilters(
        **{
            **search_profile.filters.model_dump(),
            "target_roles": tuple(catalog.by_id(identifier).title for identifier in selected),
        }
    )
    values["warnings"] = tuple(
        warning
        for warning in search_profile.warnings
        if warning != PlanningWarning.ROLE_SELECTION_REQUIRED
    )
    return CandidateSearchProfile.model_validate(values)
