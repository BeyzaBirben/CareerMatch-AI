import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from careermatch.contracts.titles import SeniorityEvidence
from careermatch.matching.hybrid.config import OrderingPolicy
from careermatch.matching.hybrid.models import (
    Components,
    EvidenceAssessment,
    JobRequirements,
    QualificationEvidence,
    QualificationTier,
    Quality,
    SkillMatch,
)

POLICY_SPECS: dict[OrderingPolicy, tuple[str, dict[str, float]]] = {
    "legacy": ("legacy_v1", {}),
    "coverage_adjusted": ("coverage_adjusted_v1", {"alpha": 0.25}),
    "evidence_aware": ("evidence_aware_v1", {"prior": 0.50, "shrinkage": 0.30}),
    "evidence_grouped": ("evidence_grouped_v1", {"positive_threshold": 0.50}),
}
COMPONENT_ORDER = ("retrieval", "skills", "experience", "role")


@dataclass(frozen=True, repr=False)
class OrderedEntry:
    payload: Any
    identity: str
    legacy_score: float | None
    legacy_rank: int
    ordering_score: float | None
    band: int
    policy: OrderingPolicy
    version: str
    parameters: dict[str, float]
    reasons: tuple[str, ...]


def _check_unit(value: float, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be numeric.")
    numeric = float(value)
    if not math.isfinite(numeric) or not 0.0 <= numeric <= 1.0:
        raise ValueError(f"{label} must be finite and within [0, 1].")
    return numeric


def validate_policy_parameters(
    policy: OrderingPolicy, parameters: Mapping[str, float] | None = None
) -> tuple[str, dict[str, float]]:
    if policy not in POLICY_SPECS:
        raise ValueError(f"Unsupported ordering policy: {policy}")
    version, defaults = POLICY_SPECS[policy]
    merged = dict(defaults)
    if parameters:
        unknown = set(parameters) - set(defaults)
        if unknown:
            raise ValueError(f"Unsupported parameters for {policy}: {sorted(unknown)}")
        for key, value in parameters.items():
            merged[key] = _check_unit(value, key)
    return version, merged


def qualification_tier(
    skills: SkillMatch, requirements: JobRequirements, components: Components
) -> QualificationTier:
    if all(getattr(components, name) is None for name in COMPONENT_ORDER):
        return "unscorable"
    has_required = skills.required is not None
    has_positive_exp = (
        components.experience is not None
        and requirements.minimum_years is not None
        and requirements.minimum_years > 0
    )
    if has_required or has_positive_exp:
        return "structured_qualification_evidence"
    has_preferred = skills.preferred is not None
    has_zero_exp = (
        components.experience is not None
        and requirements.minimum_years is not None
        and requirements.minimum_years == 0
    )
    if has_preferred or has_zero_exp:
        return "limited_qualification_evidence"
    if components.role is not None:
        return "text_and_role_only"
    return "retrieval_only"


def assess_qualification_evidence(
    skills: SkillMatch,
    requirements: JobRequirements,
    components: Components,
    quality: Quality,
    *,
    seniority: SeniorityEvidence | None = None,
) -> QualificationEvidence:
    tier = qualification_tier(skills, requirements, components)
    positive: list[str] = []
    negative: list[str] = []
    unsupported: list[str] = []
    unassessable: list[str] = []

    if components.retrieval is not None:
        positive.append("TEXTUAL_RETRIEVAL_AVAILABLE")
    if components.role is not None:
        if components.role > 0:
            positive.append("CANONICAL_ROLE_MATCH")
        else:
            negative.append("CANONICAL_ROLE_DIFFERENT")
    else:
        unassessable.append("UNKNOWN_ROLE_COMPARISON")

    if skills.required is not None:
        if skills.matched_required:
            positive.append("MANDATORY_SKILLS_SUPPORTED")
        if skills.missing_required:
            unsupported.append("MANDATORY_SKILLS_UNSUPPORTED")
    elif skills.preferred is not None:
        unassessable.append("PREFERRED_ONLY_SKILL_REQUIREMENTS")
    else:
        unassessable.append("NO_ASSESSABLE_SKILL_REQUIREMENTS")

    if skills.preferred is not None:
        if skills.matched_preferred:
            positive.append("PREFERRED_SKILLS_SUPPORTED")
        if skills.missing_preferred:
            unsupported.append("PREFERRED_SKILLS_UNSUPPORTED")

    if any(obs.evidence in ("negated", "excluded") for obs in skills.observations):
        negative.append("EXPLICIT_CANDIDATE_CONTRADICTION")

    if not quality.candidate_skill_evidence or (
        (skills.required is not None or skills.preferred is not None)
        and any(obs.evidence == "not_observed" for obs in skills.observations)
    ):
        unassessable.append("MISSING_CANDIDATE_SKILL_EVIDENCE")

    if components.experience is not None:
        if requirements.minimum_years == 0:
            positive.append("EXPLICIT_ZERO_EXPERIENCE_MET")
        elif components.experience == 1.0:
            positive.append("EXPERIENCE_MINIMUM_MET")
        else:
            negative.append("EXPERIENCE_SHORTFALL")
    else:
        if requirements.experience_scope == "specific" or any(
            entry.scope == "specific" for entry in requirements.experience
        ):
            unassessable.append("TECHNOLOGY_TENURE_UNASSESSABLE")
        if requirements.minimum_years is None:
            unassessable.append("NO_GENERAL_EXPERIENCE_REQUIREMENT")
        if not quality.candidate_years_known:
            unassessable.append("MISSING_CANDIDATE_EXPERIENCE")

    if (
        requirements.experience_scope == "general" and requirements.minimum_years == 0
    ) or any(entry.kind == "not_required" for entry in requirements.experience):
        unassessable.append("EXPLICIT_NO_EXPERIENCE_REQUIRED")

    if (
        skills.uncertain
        or skills.unknown
        or requirements.experience_scope == "uncertain"
        or "CONTRADICTORY_REQUIREMENTS" in requirements.warnings
        or "CONTRADICTORY_EXPERIENCE" in requirements.warnings
        or "UNKNOWN_JOB_SKILL" in requirements.warnings
    ):
        unassessable.append("UNKNOWN_OR_CONTRADICTORY_REQUIREMENTS")

    if seniority is not None:
        if seniority.status == "unknown":
            unassessable.append("SENIORITY_UNKNOWN")
        elif seniority.status == "conflicting":
            unassessable.append("SENIORITY_CONFLICTING")

    unassessable_components = tuple(
        name for name in COMPONENT_ORDER if getattr(components, name) is None
    )
    return QualificationEvidence(
        tier=tier,
        has_assessable_qualification=(
            components.skills is not None or components.experience is not None
        ),
        positive_signals=tuple(dict.fromkeys(positive)),
        negative_signals=tuple(dict.fromkeys(negative)),
        unsupported_signals=tuple(dict.fromkeys(unsupported)),
        unassessable_signals=tuple(dict.fromkeys(unassessable)),
        unassessable_components=unassessable_components,
    )


def enrich_qualification_seniority(
    qualification: QualificationEvidence | None, seniority: SeniorityEvidence | None
) -> QualificationEvidence | None:
    if qualification is None or seniority is None:
        return qualification
    extra: list[str] = []
    if seniority.status == "unknown":
        extra.append("SENIORITY_UNKNOWN")
    elif seniority.status == "conflicting":
        extra.append("SENIORITY_CONFLICTING")
    if not extra:
        return qualification
    merged = tuple(dict.fromkeys((*qualification.unassessable_signals, *extra)))
    return qualification.model_copy(update={"unassessable_signals": merged})


def policy_score(
    legacy_score: float | None,
    available_weight: float,
    policy: OrderingPolicy,
    parameters: Mapping[str, float] | None = None,
) -> float | None:
    _, params = validate_policy_parameters(policy, parameters)
    coverage = _check_unit(available_weight, "available_weight")
    if legacy_score is None:
        return None
    score = _check_unit(legacy_score, "legacy_score")
    if coverage == 0.0:
        return None
    if policy in ("legacy", "evidence_grouped"):
        return score
    if policy == "coverage_adjusted":
        adjusted = score * (coverage ** params["alpha"])
        return min(1.0, max(0.0, adjusted))
    prior = min(params["prior"], score)
    missing = max(0.0, 1.0 - coverage)
    denominator = coverage + params["shrinkage"] * missing
    if denominator <= 0.0:
        return None
    shrunk = (coverage * score + params["shrinkage"] * missing * prior) / denominator
    return min(1.0, max(0.0, shrunk))


def ordering_band(
    legacy_score: float | None,
    assessment: EvidenceAssessment,
    qualification: QualificationEvidence,
    policy: OrderingPolicy,
    parameters: Mapping[str, float] | None = None,
) -> int:
    _, params = validate_policy_parameters(policy, parameters)
    if policy != "evidence_grouped" or legacy_score is None:
        return 0
    if (
        qualification.has_assessable_qualification
        and assessment.requirement_evidence == "positive_observed"
        and legacy_score >= params["positive_threshold"]
    ):
        return 0
    if (
        qualification.has_assessable_qualification
        and assessment.requirement_evidence == "insufficient_positive_evidence"
    ):
        return 2
    return 1


def order_entries(
    entries: Sequence[
        tuple[Any, str, float | None, float, EvidenceAssessment, QualificationEvidence]
    ],
    policy: OrderingPolicy,
    parameters: Mapping[str, float] | None = None,
) -> tuple[OrderedEntry, ...]:
    version, params = validate_policy_parameters(policy, parameters)
    if not entries:
        return ()

    legacy_sorted = sorted(
        entries,
        key=lambda item: (item[2] is None, -(item[2] or 0.0), item[1]),
    )
    legacy_ranks = {item[1]: idx for idx, item in enumerate(legacy_sorted, 1)}

    prepared = []
    for payload, identity, score, coverage, assessment, qualification in entries:
        alt_score = policy_score(score, coverage, policy, params)
        band = ordering_band(score, assessment, qualification, policy, params)
        prepared.append(
            (
                payload,
                identity,
                score,
                legacy_ranks[identity],
                alt_score,
                band,
                coverage,
            )
        )

    ordered = sorted(
        prepared,
        key=lambda item: (
            item[4] is None,
            item[5],
            -(item[4] or 0.0),
            -(item[2] or 0.0),
            item[1],
        ),
    )

    output: list[OrderedEntry] = []
    for new_rank, (payload, identity, score, legacy_rank, alt_score, band, coverage) in enumerate(
        ordered, 1
    ):
        reasons: list[str] = []
        if policy == "legacy":
            reasons.append("ORDERING_LEGACY_DEFAULT")
        elif policy == "coverage_adjusted":
            reasons.append(
                "ORDERING_COVERAGE_ADJUSTED"
                if coverage < 1.0 - 1e-12
                else "ORDERING_FULL_COMPONENT_COVERAGE"
            )
        elif policy == "evidence_aware":
            reasons.append(
                "ORDERING_EVIDENCE_SHRINKAGE_APPLIED"
                if coverage < 1.0 - 1e-12
                else "ORDERING_FULL_COMPONENT_COVERAGE"
            )
        else:
            if band == 0:
                reasons.append("ORDERING_GROUP_POSITIVE_QUALIFICATION")
            elif band == 2:
                reasons.append("ORDERING_GROUP_INSUFFICIENT_QUALIFICATION")
            else:
                reasons.append("ORDERING_GROUP_LIMITED_EVIDENCE")

        if policy != "legacy":
            if new_rank < legacy_rank:
                reasons.append("ORDERING_RANK_PROMOTED")
            elif new_rank > legacy_rank:
                reasons.append("ORDERING_RANK_DEMOTED")
            else:
                reasons.append("ORDERING_RANK_UNCHANGED")

        output.append(
            OrderedEntry(
                payload=payload,
                identity=identity,
                legacy_score=score,
                legacy_rank=legacy_rank,
                ordering_score=alt_score,
                band=band,
                policy=policy,
                version=version,
                parameters=dict(params),
                reasons=tuple(reasons),
            )
        )
    return tuple(output)
