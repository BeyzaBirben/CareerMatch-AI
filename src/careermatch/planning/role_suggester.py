from collections.abc import Sequence

from careermatch.planning.exceptions import PlanningError, PlanningErrorCode
from careermatch.planning.models import RoleGroupEvidence, RoleSuggestion
from careermatch.planning.role_catalog import RoleCatalog, load_role_catalog, resolve_skill
from careermatch.skills import SkillExtractionError, SkillNormalizer, SkillTaxonomy, load_taxonomy


def suggest_roles(
    skills: Sequence[str],
    role_catalog: RoleCatalog | None = None,
    *,
    taxonomy: SkillTaxonomy | None = None,
    max_suggestions: int = 3,
) -> tuple[RoleSuggestion, ...]:
    if type(max_suggestions) is not int or not 1 <= max_suggestions <= 5:
        raise PlanningError(PlanningErrorCode.INVALID_LIMITS)
    if not isinstance(skills, (tuple, list)) or len(skills) > 101:
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
    taxonomy = taxonomy if taxonomy is not None else load_taxonomy()
    catalog = role_catalog if role_catalog is not None else load_role_catalog(taxonomy=taxonomy)
    catalog.validate_taxonomy(taxonomy)
    normalizer = SkillNormalizer(taxonomy)
    try:
        selected = {resolve_skill(value, taxonomy, normalizer) for value in skills}
    except (SkillExtractionError, TypeError):
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES) from None
    suggestions = []
    seen = set()
    for role in catalog.roles:
        identifier = catalog.canonical_id(role.id)
        if identifier in seen:
            continue
        seen.add(identifier)
        role = catalog.by_id(identifier)
        evidence = tuple(
            RoleGroupEvidence(
                group_id=group.id, skill_ids=tuple(sorted(selected & set(group.skill_ids)))
            )
            for group in role.core_groups
            if selected & set(group.skill_ids)
        )
        if len(evidence) != len(role.core_groups):
            continue
        support = tuple(sorted(selected & set(role.supporting_skills)))
        support_ratio = (
            len(support) / len(role.supporting_skills) if role.supporting_skills else 0.0
        )
        suggestions.append(
            RoleSuggestion(
                role_id=role.id,
                title=role.title,
                title_tr=role.title_tr,
                category=role.category.value,
                core_evidence=evidence,
                matched_supporting_skill_ids=support,
                rule_score=round(0.8 + 0.2 * support_ratio, 6),
            )
        )
    return tuple(
        sorted(suggestions, key=lambda value: (-value.rule_score, value.role_id))[:max_suggestions]
    )
