from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import (
    NonNegativeFloat,
    PositiveInt,
    Text,
    TextList,
    UnitScore,
)
from careermatch.planning.exceptions import PlanningError, PlanningErrorCode
from careermatch.planning.validation import Identifier, bounded_terms
from careermatch.schemas import SearchFilters


class PlanStatus(StrEnum):
    READY = "ready"
    NEEDS_ROLE_SELECTION = "needs_role_selection"
    INSUFFICIENT_INFORMATION = "insufficient_information"
    INVALID_PREFERENCES = "invalid_preferences"


class RoleSource(StrEnum):
    USER_SELECTION = "user_selection"
    FILTER_ROLE = "filter_role"
    APPROVED_SUGGESTION = "approved_suggestion"
    APPROVED_KEYWORD = "approved_keyword"
    PROFILE_PREFERENCE = "profile_preference"


class QueryType(StrEnum):
    BROAD = "broad"
    SKILL_SPECIFIC = "skill_specific"


class SeniorityPreference(StrEnum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    PRINCIPAL = "principal"
    INTERNSHIP = "internship"


class PlanningWarning(StrEnum):
    UNKNOWN_CONFIRMED_SKILL = "UNKNOWN_CONFIRMED_SKILL_OMITTED"
    UNKNOWN_DETECTED_SKILL = "UNKNOWN_DETECTED_SKILL_OMITTED"
    UNKNOWN_PROFILE_ROLE = "UNKNOWN_PROFILE_ROLE_OMITTED"
    KEYWORDS_REQUIRE_APPROVAL = "KEYWORDS_REQUIRE_APPROVAL"
    DETECTED_SKILLS_REQUIRE_APPROVAL = "DETECTED_SKILLS_REQUIRE_APPROVAL"
    ROLE_SELECTION_REQUIRED = "ROLE_SELECTION_REQUIRED"
    NO_APPROVED_SKILLS = "NO_APPROVED_SKILL_SIGNALS"
    SELECTED_ROLE_NOT_SUGGESTED = "SELECTED_ROLE_SKILL_SIGNALS_INCOMPLETE"
    QUERY_LIMIT_REACHED = "QUERY_LIMIT_REACHED"
    UNSAFE_PREFERENCES = "INVALID_SEARCH_PREFERENCES"
    PROVIDER_CAPABILITIES_UNVERIFIED = "PROVIDER_CAPABILITIES_UNVERIFIED"


class SearchPreferences(ContractModel):
    selected_roles: TextList = Field(default=(), repr=False)
    rejected_roles: TextList = Field(default=(), repr=False)
    excluded_skills: TextList = Field(default=(), repr=False)
    additional_confirmed_skills: TextList = Field(default=(), repr=False)
    accepted_detected_skills: TextList | None = Field(default=None, repr=False)
    use_detected_skills: bool = Field(default=False, strict=True)
    approve_keywords: bool = Field(default=False, strict=True)
    query_language: Literal["en", "tr"] = "en"
    seniority: SeniorityPreference | None = None
    filters: SearchFilters | None = None

    @field_validator(
        "selected_roles",
        "rejected_roles",
        "excluded_skills",
        "additional_confirmed_skills",
        "accepted_detected_skills",
        mode="before",
    )
    @classmethod
    def check_sizes(cls, values: Any) -> Any:
        bounded_terms(values)
        return values


@dataclass(frozen=True)
class PlanningLimits:
    max_queries: int = 3
    max_suggestions: int = 3
    max_phrase_characters: int = 100

    def __post_init__(self) -> None:
        if (
            type(self.max_queries) is not int
            or not 1 <= self.max_queries <= 5
            or type(self.max_suggestions) is not int
            or not 1 <= self.max_suggestions <= 5
            or type(self.max_phrase_characters) is not int
            or not 30 <= self.max_phrase_characters <= 120
        ):
            raise PlanningError(PlanningErrorCode.INVALID_LIMITS)


class RoleGroupEvidence(ContractModel):
    group_id: Identifier
    skill_ids: tuple[Identifier, ...] = Field(min_length=1)


class RoleSuggestion(ContractModel):
    role_id: Identifier
    title: Text
    title_tr: str | None = None
    category: Text
    core_evidence: tuple[RoleGroupEvidence, ...]
    matched_supporting_skill_ids: tuple[Identifier, ...] = ()
    rule_score: UnitScore
    reason_codes: tuple[str, ...] = ("ALL_CORE_GROUPS_OBSERVED", "SKILL_OVERLAP_NOT_QUALIFICATION")
    status: Literal["suggested"] = "suggested"
    score_interpretation: Literal["rule_based_skill_overlap"] = "rule_based_skill_overlap"


class RoleSelection(ContractModel):
    role_id: Identifier
    source: RoleSource


class CandidateSearchProfile(ContractModel):
    profile_id: UUID = Field(exclude=True, repr=False)
    confirmed_skill_ids: tuple[Identifier, ...] = ()
    detected_skill_ids: tuple[Identifier, ...] = ()
    accepted_detected_skill_ids: tuple[Identifier, ...] = ()
    excluded_skill_ids: tuple[Identifier, ...] = ()
    keyword_skill_ids: tuple[Identifier, ...] = ()
    selected_roles: tuple[RoleSelection, ...] = ()
    profile_role_ids: tuple[Identifier, ...] = ()
    rejected_role_ids: tuple[Identifier, ...] = ()
    suggested_roles: tuple[RoleSuggestion, ...] = ()
    years_experience: NonNegativeFloat | None = Field(default=None, exclude=True, repr=False)
    filters: SearchFilters = Field(default_factory=SearchFilters)
    query_language: Literal["en", "tr"] = "en"
    seniority: SeniorityPreference | None = None
    taxonomy_version: Text
    role_catalog_version: Text
    warnings: tuple[PlanningWarning, ...] = ()

    @model_validator(mode="after")
    def check_approval_sets(self) -> Self:
        if not set(self.accepted_detected_skill_ids) <= set(self.detected_skill_ids):
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
        if set(self.excluded_skill_ids) & (
            set(self.confirmed_skill_ids)
            | set(self.detected_skill_ids)
            | set(self.keyword_skill_ids)
        ):
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
        selected = [selection.role_id for selection in self.selected_roles]
        if len(selected) != len(set(selected)) or set(selected) & set(self.rejected_role_ids):
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
        return self

    @property
    def approved_skill_ids(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.confirmed_skill_ids, *self.accepted_detected_skill_ids)))

    def __iter__(self) -> Iterator[tuple[str, Any]]:
        return iter(self.model_dump().items())


class JobSearchQuery(ContractModel):
    phrase: Text = Field(max_length=120)
    role_id: Identifier
    approved_skill_ids: tuple[Identifier, ...] = Field(default=(), max_length=1)
    approved_skill_keywords: tuple[Text, ...] = Field(default=(), max_length=1)
    priority: PositiveInt
    query_type: QueryType
    role_source: RoleSource
    language: Literal["en", "tr"]
    seniority: SeniorityPreference | None = None
    reason_codes: tuple[str, ...]

    @model_validator(mode="after")
    def check_query_shape(self) -> Self:
        if len(self.approved_skill_ids) != len(self.approved_skill_keywords):
            raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
        if (self.query_type == QueryType.BROAD) != (not self.approved_skill_ids):
            raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
        return self


class JobSearchPlan(ContractModel):
    status: PlanStatus
    queries: tuple[JobSearchQuery, ...] = Field(default=(), max_length=5)
    filters: SearchFilters = Field(default_factory=SearchFilters)
    suggested_roles: tuple[RoleSuggestion, ...] = ()
    warnings: tuple[PlanningWarning, ...] = ()
    taxonomy_version: Text
    role_catalog_version: Text

    @model_validator(mode="after")
    def check_plan_status(self) -> Self:
        if (self.status == PlanStatus.READY) != bool(self.queries):
            raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
        if self.queries and tuple(query.priority for query in self.queries) != tuple(
            range(1, len(self.queries) + 1)
        ):
            raise PlanningError(PlanningErrorCode.UNSAFE_PLAN)
        return self

    def to_discovery_payload(self) -> dict[str, Any]:
        from careermatch.planning.query_builder import discovery_payload

        return discovery_payload(self)
