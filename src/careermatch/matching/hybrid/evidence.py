from collections import defaultdict

from pydantic import Field

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import NonNegativeFloat
from careermatch.matching.hybrid.models import Evidence
from careermatch.planning import (
    CandidateSearchProfile,
    RoleCatalog,
    SearchPreferences,
    prepare_search_profile,
)
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.skills import SkillExtractionError, SkillExtractor, SkillNormalizer, SkillWarning


class CandidateEvidence(ContractModel):
    skills: dict[str, Evidence] = Field(exclude=True, repr=False)
    years: NonNegativeFloat | None = Field(exclude=True, repr=False)
    roles: tuple[str, ...] = Field(exclude=True, repr=False)
    filters: SearchFilters = Field(exclude=True, repr=False)


def prepare_evidence(
    candidate: CandidateProfile,
    preferences: SearchPreferences | CandidateSearchProfile | None,
    extractor: SkillExtractor,
    catalog: RoleCatalog,
) -> CandidateEvidence:
    names = {skill.id: skill.name for skill in extractor.taxonomy.skills}
    if isinstance(preferences, CandidateSearchProfile):
        plan = CandidateSearchProfile.model_validate(preferences)
        identifiers = {
            *plan.confirmed_skill_ids,
            *plan.detected_skill_ids,
            *plan.excluded_skill_ids,
        }
        if (
            plan.profile_id != candidate.profile_id
            or plan.taxonomy_version != extractor.taxonomy.version
            or plan.role_catalog_version != catalog.version
            or not identifiers <= names.keys()
            or any(
                catalog.canonical_id(role.role_id) != role.role_id for role in plan.selected_roles
            )
        ):
            raise ValueError("Incompatible approved search profile.")
    else:
        plan = prepare_search_profile(
            candidate, preferences, role_catalog=catalog, taxonomy=extractor.taxonomy
        )
    observed = {}
    span_names = set()
    normalizer = SkillNormalizer(extractor.taxonomy)
    for span in candidate.evidence_spans or ():
        if span.field == "skill":
            try:
                span_names.add(normalizer.identify(candidate.clean_text[span.start : span.end]).id)
            except SkillExtractionError:
                continue
    reusable = (
        bool(span_names)
        and set(plan.detected_skill_ids) <= span_names
        and span_names <= set(plan.detected_skill_ids) | set(plan.excluded_skill_ids)
        and not set(candidate.extraction_warnings).intersection(SkillWarning)
    )
    if reusable:
        observed.update(dict.fromkeys(span_names, "detected_positive"))
    else:
        statuses = defaultdict(set)
        for mention in extractor.extract(candidate.clean_text).mentions:
            statuses[mention.skill_id].add(mention.status.value)
        for skill, values in statuses.items():
            if "positive" in values and "negated" in values:
                observed[skill] = "ambiguous"
            elif "negated" in values:
                observed[skill] = "negated"
            elif "positive" in values:
                observed[skill] = "detected_positive"
            elif "ambiguous" in values:
                observed[skill] = "ambiguous"
            else:
                observed[skill] = "learning"
    for skill in plan.detected_skill_ids:
        observed.setdefault(skill, "detected_positive")
    observed.update(dict.fromkeys(plan.accepted_detected_skill_ids, "user_accepted"))
    observed.update(dict.fromkeys(plan.confirmed_skill_ids, "user_confirmed"))
    observed.update(dict.fromkeys(plan.excluded_skill_ids, "excluded"))
    return CandidateEvidence(
        skills={names[key]: category for key, category in observed.items()},
        years=candidate.years_experience,
        roles=tuple(role.role_id for role in plan.selected_roles),
        filters=plan.filters,
    )
