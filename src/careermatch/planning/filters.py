from careermatch.planning.exceptions import PlanningError, PlanningErrorCode
from careermatch.planning.role_catalog import RoleCatalog, resolve_skill
from careermatch.planning.validation import UUID_PATTERN, bounded_terms, safe_location
from careermatch.schemas import SearchFilters
from careermatch.skills import SkillExtractionError, SkillNormalizer, SkillTaxonomy


def normalize_filters(
    filters: SearchFilters,
    catalog: RoleCatalog,
    taxonomy: SkillTaxonomy,
    *,
    approve_keywords: bool,
) -> tuple[SearchFilters, tuple[str, ...], tuple[str, ...]]:
    filters = SearchFilters.model_validate(filters)
    bounded_terms(filters.target_roles)
    bounded_terms(filters.keywords)
    roles = tuple(dict.fromkeys(catalog.resolve(value).id for value in filters.target_roles))
    skill_ids = []
    keyword_roles = []
    normalizer = SkillNormalizer(taxonomy)
    if approve_keywords:
        for keyword in filters.keywords or ():
            try:
                skill_ids.append(resolve_skill(keyword, taxonomy, normalizer))
            except SkillExtractionError:
                keyword_roles.append(catalog.resolve(keyword).id)
    if any(UUID_PATTERN.fullmatch(provider) for provider in filters.providers or ()):
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    names = {skill.id: skill.name for skill in taxonomy.skills}
    keywords = tuple(dict.fromkeys(names[value] for value in skill_ids)) or None
    result = SearchFilters(
        **{
            **filters.model_dump(),
            "keywords": keywords,
            "target_roles": tuple(catalog.by_id(value).title for value in roles),
            "city": safe_location(filters.city),
            "country": safe_location(filters.country),
        }
    )
    return result, tuple(dict.fromkeys(skill_ids)), tuple(dict.fromkeys(keyword_roles))
