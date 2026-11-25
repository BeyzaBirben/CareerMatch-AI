import math

from careermatch.matching.hybrid.config import HybridRankingConfig
from careermatch.matching.hybrid.evidence import CandidateEvidence
from careermatch.matching.hybrid.models import (
    Components,
    JobRequirements,
    SkillMatch,
    SkillObservation,
)
from careermatch.planning import RoleCatalog


def match_skills(
    profile: CandidateEvidence, requirements: JobRequirements, config: HybridRankingConfig
) -> SkillMatch:
    values = {
        "user_confirmed": config.confirmed,
        "user_accepted": config.accepted,
        "detected_positive": config.positive,
    }
    scores = {"required": [], "preferred": []}
    matched = {"required": set(), "preferred": set()}
    missing = {"required": set(), "preferred": set()}
    alternatives, unclassified, uncertain, learning = set(), set(), set(), set()
    observations = {}
    for unit in requirements.units:
        if unit.category not in scores:
            if unit.category == "unclassified":
                unclassified.update(unit.skills)
            if unit.category == "uncertain":
                uncertain.update(unit.skills)
            continue
        credit = 0.0
        positive = []
        for name in unit.skills:
            evidence = profile.skills.get(name, "not_observed")
            observations[name] = evidence
            if evidence in values:
                positive.append(name)
                credit = max(credit, values[evidence])
            elif evidence == "learning":
                learning.add(name)
            elif evidence == "ambiguous":
                uncertain.add(name)
        scores[unit.category].append(credit)
        group_label = " / ".join(unit.skills)
        if positive:
            matched[unit.category].update(positive)
            if len(unit.skills) > 1:
                alternatives.add(group_label)
        else:
            missing[unit.category].add(group_label)
    category_weights = {"required": config.required, "preferred": config.preferred}
    averages = {
        key: math.fsum(group) / len(group) if group else None for key, group in scores.items()
    }
    weight = sum(category_weights[k] for k, value in averages.items() if value is not None)
    total = sum(category_weights[k] * value for k, value in averages.items() if value is not None)
    return SkillMatch(
        required=averages["required"],
        preferred=averages["preferred"],
        score=min(1.0, total / weight) if weight else None,
        category_coverage=weight,
        observations=tuple(
            SkillObservation(name=name, evidence=kind)
            for name, kind in sorted(observations.items())
        ),
        matched_required=sorted(matched["required"]),
        matched_preferred=sorted(matched["preferred"]),
        missing_required=sorted(missing["required"]),
        missing_preferred=sorted(missing["preferred"]),
        satisfied_alternatives=sorted(alternatives),
        learning=sorted(learning),
        uncertain=sorted(uncertain),
        unclassified=sorted(unclassified),
        unknown=requirements.unknown,
    )


def match_experience(years: float | None, job: JobRequirements) -> tuple[float | None, str]:
    if job.experience_scope == "specific":
        return None, "SKILL_SPECIFIC_EXPERIENCE_UNKNOWN"
    if years is None or job.minimum_years is None or job.experience_scope != "general":
        return None, "EXPERIENCE_UNKNOWN"
    if years >= job.minimum_years:
        return 1.0, "EXPERIENCE_REQUIREMENT_MET"
    return years / job.minimum_years, "EXPERIENCE_BELOW_REQUIREMENT"


def match_role(
    roles: tuple[str, ...], job_role: str | None, catalog: RoleCatalog, partial: float
) -> tuple[float | None, str]:
    if not roles or job_role is None:
        return None, "ROLE_UNKNOWN"
    if job_role in roles:
        return 1.0, "ROLE_EXACT_MATCH"
    if any(
        job_role in {catalog.canonical_id(r) for r in catalog.by_id(role).related_roles}
        for role in roles
    ):
        return partial, "ROLE_RELATED_MATCH"
    return 0.0, "ROLE_DIFFERENT"


def combine(
    components: Components, config: HybridRankingConfig
) -> tuple[float | None, float, Components]:
    weights = config.weights.model_dump()
    values = components.model_dump()
    coverage = min(1.0, math.fsum(w for k, w in weights.items() if values[k] is not None))
    if coverage == 0:
        return None, 0.0, Components(**dict.fromkeys(weights, 0.0))
    if config.missing_policy == "available":
        effective = {
            k: min(1.0, w / coverage) if values[k] is not None else 0.0 for k, w in weights.items()
        }
    elif config.missing_policy == "neutral_half":
        effective = weights
    else:
        effective = {k: w if values[k] is not None else 0.0 for k, w in weights.items()}
    missing = 0.5 if config.missing_policy == "neutral_half" else 0.0
    score = math.fsum(
        w * (missing if values[k] is None else values[k]) for k, w in effective.items()
    )
    return min(1.0, score), coverage, Components(**effective)
