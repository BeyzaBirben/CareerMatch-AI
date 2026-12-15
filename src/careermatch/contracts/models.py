from collections.abc import Iterator
from typing import Annotated, Any, Literal, Self
from uuid import UUID, uuid4

from pydantic import (
    BeforeValidator,
    Field,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
    model_validator,
)
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel
from careermatch.contracts.enums import (
    CVFileType,
    DescriptionQuality,
    EmploymentType,
    EvidenceField,
    ProviderErrorCode,
    ProviderStatusCode,
    SourceState,
    WorkMode,
)
from careermatch.contracts.identity import job_identity, stable_url_identifier
from careermatch.contracts.titles import SeniorityChoice
from careermatch.contracts.validation import (
    ApplicationUrl,
    DocumentText,
    ExternalIdentifier,
    LanguageCode,
    MachineCode,
    NonNegativeFloat,
    NonNegativeInt,
    OptionalText,
    OptionalTextList,
    PositiveInt,
    ProviderIdentifier,
    Text,
    TextList,
    UnitScore,
    UtcDatetime,
    optional_texts,
    optional_url,
    text,
)


def enum_token(value: Any) -> str:
    return text(value).lower()


WorkModeValue = Annotated[WorkMode, BeforeValidator(enum_token)]
EmploymentTypeValue = Annotated[EmploymentType, BeforeValidator(enum_token)]
ProviderList = Annotated[tuple[ProviderIdentifier, ...] | None, BeforeValidator(optional_texts)]


class EvidenceSpan(ContractModel):
    field: EvidenceField
    start: NonNegativeInt
    end: PositiveInt

    @model_validator(mode="after")
    def validate_span(self) -> Self:
        if self.end <= self.start:
            raise PydanticCustomError("contract_span", "Evidence end must follow its start.")
        return self


class CandidateProfile(ContractModel):
    profile_id: UUID = Field(default_factory=uuid4)
    source_file_type: CVFileType
    clean_text: DocumentText = Field(min_length=1, repr=False)
    detected_skills: TextList = Field(default=(), repr=False)
    confirmed_skills: TextList = Field(default=(), repr=False)
    target_roles: TextList = Field(default=(), repr=False)
    years_experience: NonNegativeFloat | None = Field(default=None, repr=False)
    education_summary: OptionalText = Field(default=None, repr=False)
    language: LanguageCode = None
    extraction_warnings: TextList = Field(default=(), repr=False)
    evidence_spans: tuple[EvidenceSpan, ...] | None = Field(default=None, repr=False)

    @field_validator("source_file_type", mode="before")
    @classmethod
    def normalize_file_type(cls, value: Any) -> str:
        return enum_token(value).removeprefix(".")

    @model_validator(mode="after")
    def validate_evidence_offsets(self) -> Self:
        if any(span.end > len(self.clean_text) for span in self.evidence_spans or ()):
            raise PydanticCustomError("contract_span", "Evidence exceeds normalized text bounds.")
        return self

    def __iter__(self) -> Iterator[tuple[str, Any]]:
        return iter(self.model_dump().items())

    @model_serializer(mode="wrap")
    def serialize_profile(
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> dict[str, Any]:
        result = handler(self)
        if isinstance(info.context, dict) and info.context.get("include_sensitive") is True:
            return result
        return {
            name: value
            for name, value in result.items()
            if name in {"profile_id", "source_file_type", "language"}
        }


class CanonicalJob(ContractModel):
    source: ProviderIdentifier
    external_id: ExternalIdentifier = None
    title: Text
    company: OptionalText = None
    description: DocumentText = Field(default="", repr=False)
    url: Annotated[ApplicationUrl | None, BeforeValidator(optional_url)] = None
    location_text: OptionalText = None
    country: OptionalText = None
    city: OptionalText = None
    work_mode: WorkModeValue = WorkMode.UNKNOWN
    employment_type: EmploymentTypeValue = EmploymentType.UNKNOWN
    posted_at: UtcDatetime | None = None
    updated_at: UtcDatetime | None = None
    fetched_at: UtcDatetime
    source_state: SourceState
    description_quality: DescriptionQuality = DescriptionQuality.MISSING
    required_skills: TextList = ()
    preferred_skills: TextList = ()
    years_required: NonNegativeFloat | None = None
    language: LanguageCode = None

    @model_validator(mode="after")
    def validate_job_metadata(self) -> Self:
        if self.source_state in (SourceState.LIVE, SourceState.CACHED) and self.url is None:
            raise PydanticCustomError(
                "contract_job_url", "Live or cached jobs require an application URL."
            )
        if self.source == "demo" and self.source_state != SourceState.DEMO:
            raise PydanticCustomError(
                "contract_source_state", "Demo records must remain labeled demo."
            )
        if self.source == "dataset" and self.source_state != SourceState.DATASET:
            raise PydanticCustomError(
                "contract_source_state", "Historical records must remain labeled dataset."
            )
        if bool(self.description) == (self.description_quality == DescriptionQuality.MISSING):
            raise PydanticCustomError("contract_description", "Description and quality must agree.")
        if self.external_id is None:
            if self.url is None:
                raise PydanticCustomError(
                    "contract_identity", "A job needs a provider ID or application URL."
                )
            object.__setattr__(self, "external_id", stable_url_identifier(self.url))
        return self

    @property
    def identity(self) -> str:
        return job_identity(self.source, self.external_id)

    @property
    def is_live_fetched(self) -> bool:
        return self.source_state == SourceState.LIVE


class RankedJob(ContractModel):
    job: CanonicalJob
    rank: PositiveInt
    final_score: UnitScore
    semantic_score: UnitScore | None = None
    skill_score: UnitScore | None = None
    experience_score: UnitScore | None = None
    role_score: UnitScore | None = None
    matched_skills: TextList = ()
    missing_skills: TextList = ()
    unknown_skills: TextList = ()
    reason_codes: tuple[MachineCode, ...] = ()
    explanation: OptionalText = Field(default=None, repr=False)
    score_interpretation: Literal["ranking_score_not_hiring_probability"] = (
        "ranking_score_not_hiring_probability"
    )

    @field_validator("reason_codes")
    @classmethod
    def deduplicate_reason_codes(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(dict.fromkeys(value))

    @model_validator(mode="after")
    def validate_skill_categories(self) -> Self:
        matched = {value.casefold() for value in self.matched_skills}
        missing = {value.casefold() for value in self.missing_skills}
        unknown = {value.casefold() for value in self.unknown_skills}
        if matched & missing or matched & unknown or missing & unknown:
            raise PydanticCustomError(
                "contract_skill_status", "Skill status groups must be disjoint."
            )
        return self


class SearchFilters(ContractModel):
    keywords: OptionalTextList = Field(default=None, repr=False)
    target_roles: TextList = Field(default=(), repr=False)
    city: OptionalText = Field(default=None, repr=False)
    country: OptionalText = Field(default=None, repr=False)
    remote_only: bool = Field(default=False, strict=True)
    work_modes: tuple[WorkModeValue, ...] | None = None
    employment_types: tuple[EmploymentTypeValue, ...] | None = None
    providers: ProviderList = None
    max_results: Annotated[int, Field(strict=True, ge=1, le=100)] = 10
    max_age_days: PositiveInt | None = None
    seniority_levels: Annotated[tuple[SeniorityChoice, ...], Field(max_length=10)] = ()

    @field_validator("seniority_levels")
    @classmethod
    def unique_seniority_levels(cls, value: tuple[SeniorityChoice, ...]):
        return tuple(dict.fromkeys(value))

    @field_validator("work_modes", "employment_types")
    @classmethod
    def unique_enum_filters(cls, value: tuple[Any, ...] | None) -> tuple[Any, ...] | None:
        return tuple(dict.fromkeys(value)) or None if value is not None else None

    @field_validator("keywords", "target_roles", "city", "country")
    @classmethod
    def validate_query_values(cls, value: Any) -> Any:
        values = (value,) if isinstance(value, str) else value or ()
        for term in values:
            if len(term) > 120 or "@" in term or "://" in term:
                raise PydanticCustomError(
                    "contract_query", "Use short role, skill or location filters."
                )
        return value

    @model_validator(mode="after")
    def validate_remote_filter(self) -> Self:
        if self.remote_only:
            if self.work_modes is not None and set(self.work_modes) != {WorkMode.REMOTE}:
                raise PydanticCustomError(
                    "contract_remote_filter", "Remote-only filters cannot request other modes."
                )
            object.__setattr__(self, "work_modes", (WorkMode.REMOTE,))
        return self


STATUS_ERRORS = {
    ProviderStatusCode.SUCCESS: None,
    ProviderStatusCode.PARTIAL_SUCCESS: ProviderErrorCode.PARTIAL_RESULTS,
    ProviderStatusCode.UNAVAILABLE: ProviderErrorCode.PROVIDER_UNAVAILABLE,
    ProviderStatusCode.AUTHENTICATION_ERROR: ProviderErrorCode.AUTHENTICATION_FAILED,
    ProviderStatusCode.RATE_LIMITED: ProviderErrorCode.RATE_LIMITED,
    ProviderStatusCode.ERROR: ProviderErrorCode.UPSTREAM_ERROR,
}
STATUS_MESSAGES = {
    ProviderStatusCode.SUCCESS: "Search completed.",
    ProviderStatusCode.PARTIAL_SUCCESS: "Search partially completed.",
    ProviderStatusCode.UNAVAILABLE: "Provider unavailable.",
    ProviderStatusCode.AUTHENTICATION_ERROR: "Provider authentication failed.",
    ProviderStatusCode.RATE_LIMITED: "Provider rate limit reached.",
    ProviderStatusCode.ERROR: "Provider request failed.",
}


class ProviderStatus(ContractModel):
    provider: ProviderIdentifier
    status: ProviderStatusCode
    fetched_at: UtcDatetime | None = None
    result_count: NonNegativeInt = 0
    from_cache: bool = Field(default=False, strict=True)
    error_code: ProviderErrorCode | None = None
    message: OptionalText = None

    @model_validator(mode="after")
    def validate_status(self) -> Self:
        expected_code = STATUS_ERRORS[self.status]
        if self.error_code is not None and self.error_code != expected_code:
            raise PydanticCustomError(
                "contract_status_code", "Status and safe error code must agree."
            )
        expected_message = STATUS_MESSAGES[self.status]
        if self.from_cache:
            expected_message += " Response came from cache."
        if self.message is not None and self.message != expected_message:
            raise PydanticCustomError(
                "contract_safe_message", "Use the predefined safe status description."
            )
        failure = self.status not in (
            ProviderStatusCode.SUCCESS,
            ProviderStatusCode.PARTIAL_SUCCESS,
        )
        if failure and self.result_count > 0 and not self.from_cache:
            raise PydanticCustomError(
                "contract_provider_results", "Failed live responses cannot claim results."
            )
        object.__setattr__(self, "error_code", expected_code)
        object.__setattr__(self, "message", expected_message)
        return self

    @property
    def is_live_response(self) -> bool:
        return (
            self.status == ProviderStatusCode.SUCCESS
            and not self.from_cache
            and self.fetched_at is not None
        )
