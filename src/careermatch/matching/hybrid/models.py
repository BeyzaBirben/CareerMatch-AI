from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from careermatch.contracts.base import ContractModel
from careermatch.contracts.titles import RoleEvidence
from careermatch.contracts.validation import (
    MachineCode,
    NonNegativeFloat,
    NonNegativeInt,
    PositiveInt,
    UnitScore,
)
from careermatch.matching.hybrid.config import OrderingPolicy, Weights
from careermatch.schemas import CanonicalJob, DescriptionQuality, RankedJob

Category = Literal["required", "preferred", "unclassified", "not_required", "uncertain", "learning"]
Evidence = Literal[
    "user_confirmed",
    "user_accepted",
    "detected_positive",
    "learning",
    "negated",
    "ambiguous",
    "excluded",
    "not_observed",
]
RawCosine = Annotated[float, Field(strict=True, ge=-1, le=1, allow_inf_nan=False)]


class Requirement(ContractModel):
    category: Category
    skills: tuple[str, ...] = Field(min_length=1)
    source: Literal["structured", "description"]
    locations: tuple[tuple[NonNegativeInt, PositiveInt], ...] = ()


ExperienceScope = Literal["general", "specific", "uncertain"]
ExperienceKind = Literal["mandatory", "preferred", "not_required", "uncertain"]


class ExperienceEvidence(ContractModel):
    scope: ExperienceScope
    kind: ExperienceKind
    minimum_years: NonNegativeFloat | None = None
    maximum_years: NonNegativeFloat | None = None
    unit: Literal["years", "months"] | None = None
    skills: tuple[str, ...] = ()
    source: Literal["structured", "description"]
    location: tuple[NonNegativeInt, PositiveInt] | None = None


class JobRequirements(ContractModel):
    units: tuple[Requirement, ...]
    unknown: tuple[str, ...]
    minimum_years: NonNegativeFloat | None
    experience_scope: ExperienceScope
    warnings: tuple[MachineCode, ...]
    experience: tuple[ExperienceEvidence, ...] = ()
    interpretation_version: str | None = None


class RetrievalComponent(ContractModel):
    lexical: UnitScore
    semantic: RawCosine
    normalized_semantic: UnitScore
    lexical_rank: PositiveInt
    semantic_rank: PositiveInt
    lexical_tied_rank: NonNegativeFloat
    semantic_tied_rank: NonNegativeFloat
    lexical_weight: UnitScore
    semantic_weight: UnitScore
    score: UnitScore | None
    warnings: tuple[MachineCode, ...]


class SkillObservation(ContractModel):
    name: str
    evidence: Evidence


class SkillMatch(ContractModel):
    required: UnitScore | None
    preferred: UnitScore | None
    score: UnitScore | None
    category_coverage: UnitScore
    observations: tuple[SkillObservation, ...]
    matched_required: tuple[str, ...]
    matched_preferred: tuple[str, ...]
    missing_required: tuple[str, ...]
    missing_preferred: tuple[str, ...]
    satisfied_alternatives: tuple[str, ...]
    uncertain: tuple[str, ...]
    learning: tuple[str, ...]
    unclassified: tuple[str, ...]
    unknown: tuple[str, ...]


class Components(ContractModel):
    retrieval: UnitScore | None
    skills: UnitScore | None
    experience: UnitScore | None
    role: UnitScore | None


RequirementKind = Literal["required_skills", "preferred_skills", "experience_minimum"]
RankingBasis = Literal[
    "retrieval_only", "structured_only", "retrieval_and_structured", "unscorable"
]
EvidenceStatus = Literal["positive_observed", "insufficient_positive_evidence", "not_assessable"]


class EvidenceAssessment(ContractModel):
    ranking_basis: RankingBasis
    description_quality: DescriptionQuality
    evaluated_requirements: tuple[RequirementKind, ...]
    positively_supported: tuple[RequirementKind, ...]
    requirement_evidence: EvidenceStatus
    absolute_suitability: Literal["undetermined"] = "undetermined"

    @model_validator(mode="after")
    def check_support(self) -> Self:
        evaluated = set(self.evaluated_requirements)
        supported = set(self.positively_supported)
        if (
            len(evaluated) != len(self.evaluated_requirements)
            or len(supported) != len(self.positively_supported)
            or not supported <= evaluated
            or self.requirement_evidence
            != self.status(self.evaluated_requirements, self.positively_supported)
        ):
            raise ValueError("Inconsistent requirement evidence.")
        return self

    @staticmethod
    def status(
        evaluated: tuple[RequirementKind, ...], supported: tuple[RequirementKind, ...]
    ) -> EvidenceStatus:
        if supported:
            return "positive_observed"
        return "insufficient_positive_evidence" if evaluated else "not_assessable"

    @classmethod
    def assess(
        cls,
        quality: DescriptionQuality,
        skills: SkillMatch,
        minimum_years: float | None,
        components: Components,
        weights: Weights,
    ) -> Self:
        used = {
            key
            for key, weight in weights.model_dump().items()
            if weight > 0 and getattr(components, key) is not None
        }
        if "retrieval" in used:
            basis = "retrieval_and_structured" if len(used) > 1 else "retrieval_only"
        else:
            basis = "structured_only" if used else "unscorable"
        checks = (
            ("required_skills", skills.required is not None, bool(skills.matched_required)),
            ("preferred_skills", skills.preferred is not None, bool(skills.matched_preferred)),
            (
                "experience_minimum",
                components.experience is not None and bool(minimum_years),
                components.experience == 1.0,
            ),
        )
        evaluated = tuple(kind for kind, available, _ in checks if available)
        supported = tuple(kind for kind, available, positive in checks if available and positive)
        return cls(
            ranking_basis=basis,
            description_quality=quality,
            evaluated_requirements=evaluated,
            positively_supported=supported,
            requirement_evidence=cls.status(evaluated, supported),
        )


class Quality(ContractModel):
    configured_weights: Weights
    available_weight: UnitScore
    effective_weights: Components
    required_known: bool
    preferred_known: bool
    candidate_skill_evidence: bool
    candidate_years_known: bool
    job_years_known: bool
    role_preference_known: bool


QualificationTier = Literal[
    "structured_qualification_evidence",
    "limited_qualification_evidence",
    "text_and_role_only",
    "retrieval_only",
    "unscorable",
]


class QualificationEvidence(ContractModel):
    tier: QualificationTier
    has_assessable_qualification: bool
    positive_signals: tuple[MachineCode, ...]
    negative_signals: tuple[MachineCode, ...]
    unsupported_signals: tuple[MachineCode, ...] = ()
    unassessable_signals: tuple[MachineCode, ...]
    unassessable_components: tuple[str, ...]


class HybridMatch(ContractModel):
    method: Literal["hybrid_rrf_v1"] = "hybrid_rrf_v1"
    job: CanonicalJob
    rank: PositiveInt
    final_score: UnitScore | None
    lexical_model_id: str
    semantic_model_id: str
    retrieval: RetrievalComponent
    role_evidence: RoleEvidence | None = None
    requirements: JobRequirements
    skills: SkillMatch
    components: Components
    quality: Quality
    evidence_assessment: EvidenceAssessment
    qualification_evidence: QualificationEvidence | None = None
    ordering_policy: OrderingPolicy = "legacy"
    ordering_policy_version: str = "legacy_v1"
    ordering_policy_parameters: dict[str, float] = Field(default_factory=dict)
    ordering_score: UnitScore | None = None
    legacy_rank: PositiveInt | None = None
    ordering_reasons: tuple[MachineCode, ...] = ()
    reason_codes: tuple[MachineCode, ...]
    explanation: str = Field(max_length=1400)

    @model_validator(mode="after")
    def consistent_evidence(self) -> Self:
        expected = EvidenceAssessment.assess(
            self.job.description_quality,
            self.skills,
            self.requirements.minimum_years,
            self.components,
            self.quality.configured_weights,
        )
        if self.evidence_assessment != expected or (
            (self.final_score is None) != (expected.ranking_basis == "unscorable")
        ):
            raise ValueError("Evidence assessment differs from the underlying observations.")
        return self

    @property
    def job_identity(self) -> str:
        return self.job.identity

    def to_ranked_job(self) -> RankedJob:
        if self.final_score is None:
            raise ValueError("An unscorable job has no RankedJob score.")
        matched = set((*self.skills.matched_required, *self.skills.matched_preferred))
        unknown = (
            set(
                (
                    *self.skills.uncertain,
                    *self.skills.learning,
                    *self.skills.unknown,
                    *self.skills.unclassified,
                )
            )
            - matched
        )
        missing = set((*self.skills.missing_required, *self.skills.missing_preferred)) - unknown
        return RankedJob(
            job=self.job,
            rank=self.rank,
            final_score=self.final_score,
            semantic_score=self.retrieval.normalized_semantic,
            skill_score=self.skills.score,
            experience_score=self.components.experience,
            role_score=self.components.role,
            matched_skills=sorted(matched),
            missing_skills=sorted(missing - matched),
            unknown_skills=sorted(unknown),
            reason_codes=self.reason_codes,
            explanation=self.explanation,
        )
