from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import Field

from careermatch.contracts.base import ContractModel
from careermatch.contracts.titles import RoleEvidence, SeniorityCompatibility, SeniorityEvidence
from careermatch.contracts.validation import NonNegativeFloat
from careermatch.matching.hybrid.config import OrderingPolicy
from careermatch.matching.hybrid.interpretation_cache import InterpretationCacheMetrics
from careermatch.matching.hybrid.models import (
    Components,
    EvidenceAssessment,
    JobRequirements,
    QualificationEvidence,
    Quality,
    RetrievalComponent,
    SkillMatch,
)
from careermatch.planning.models import JobSearchPlan, RoleSuggestion
from careermatch.providers.jobicy.models import GeographyAssessment, ListingMetadata
from careermatch.schemas import CandidateProfile
from careermatch.skills.models import SkillExtractionResult
from careermatch.storage.database import ROOT
from careermatch.storage.embedding_cache import CacheMetrics
from careermatch.storage.sync import SyncReport

Language = Literal["en", "tr"]
ResultLimit = Annotated[int, Field(strict=True, ge=1, le=50)]


class RecommendationConfig(ContractModel):
    pool_budget: int = Field(default=500, strict=True, ge=1, le=500)
    default_top_k: ResultLimit = 10

    @classmethod
    def load(cls) -> Self:
        return cls.model_validate_json((ROOT / "configs/recommendation.json").read_bytes())


class RecommendationOptions(ContractModel):
    mode: Literal["local", "live_if_due"] = "local"
    language: Language = "en"
    top_k: ResultLimit | None = None
    years_experience: NonNegativeFloat | None = Field(default=None, exclude=True, repr=False)
    ordering_policy: OrderingPolicy = "legacy"


class SessionResult(ContractModel):
    def __iter__(self):
        return iter(self.model_dump().items())


class ResumeAnalysis(SessionResult):
    status: Literal["ready", "invalid_resume", "insufficient_resume_text"]
    message: str
    profile: CandidateProfile | None = Field(default=None, exclude=True, repr=False)
    extraction: SkillExtractionResult | None = Field(default=None, exclude=True, repr=False)
    suggested_roles: tuple[RoleSuggestion, ...] = ()
    warnings: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    seconds: dict[str, float] = Field(default_factory=dict)


class PoolSummary(ContractModel):
    selected_fingerprint: str | None = None
    stored: int = 0
    fresh_active: int = 0
    invalid: int = 0
    compatible: int = 0
    incompatible: int = 0
    unknown: int = 0
    filter_rejected: int = 0
    filter_unverifiable: int = 0
    seniority_excluded: int = 0
    seniority_unknown: int = 0
    seniority_conflicting: int = 0
    eligible: int = 0
    selected: int = 0
    omitted: int = 0


class RecommendationItem(ContractModel):
    rank: int
    identity: str
    title: str
    employer: str | None
    url: str
    provider: str
    source_state: str
    published: datetime | None
    work_mode: str
    employment_type: str
    location: str | None
    metadata: ListingMetadata
    geography: GeographyAssessment | None
    availability: Literal["active"] = "active"
    checked_at: datetime
    fresh_until: datetime
    relative_score: float | None
    score_interpretation: Literal["relative_ranking_score"] = "relative_ranking_score"
    retrieval: RetrievalComponent
    components: Components
    quality: Quality
    skills: SkillMatch
    requirements: JobRequirements
    evidence: EvidenceAssessment
    qualification_evidence: QualificationEvidence | None = None
    ordering_policy: OrderingPolicy = "legacy"
    ordering_policy_version: str = "legacy_v1"
    ordering_policy_parameters: dict[str, float] = Field(default_factory=dict)
    ordering_score: float | None = None
    legacy_rank: int | None = None
    ordering_reasons: tuple[str, ...] = ()
    reason_codes: tuple[str, ...]
    explanation: str
    evidence_limitation: str | None = None
    role_evidence: RoleEvidence | None = None
    seniority: SeniorityEvidence | None = None
    seniority_compatibility: SeniorityCompatibility | None = None


class RecommendationResult(SessionResult):
    status: str
    message: str
    source_mode: Literal["live", "demo"]
    sync: SyncReport
    pool: PoolSummary = Field(default_factory=PoolSummary)
    recommendations: tuple[RecommendationItem, ...] = Field(default=(), repr=False)
    plan: JobSearchPlan | None = Field(default=None, exclude=True, repr=False)
    cache: CacheMetrics = Field(default_factory=CacheMetrics)
    interpretation_cache: InterpretationCacheMetrics = Field(
        default_factory=InterpretationCacheMetrics
    )
    counts: dict[str, int]
    seconds: dict[str, float]
    model_ids: dict[str, str]
    warnings: tuple[str, ...] = ()
