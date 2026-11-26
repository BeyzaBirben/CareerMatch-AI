from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import NonNegativeFloat, NonNegativeInt, UtcDatetime
from careermatch.providers.jobicy.config import Cursor, FeedQuery, JobId
from careermatch.providers.models import FetchStats, Outcome
from careermatch.schemas import CanonicalJob, EmploymentType, ProviderStatus, SearchFilters

ApiVersion = Annotated[str, Field(strict=True, pattern=r"^\d{1,4}\.\d{1,4}\.\d{1,4}$")]
ListingState = Literal["active", "closed", "unknown"]
Compatibility = Literal["compatible", "incompatible", "unknown"]


class ApiResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, hide_input_in_errors=True)
    apiVersion: ApiVersion
    statusCode: int
    success: bool

    @model_validator(mode="after")
    def check_success(self) -> Self:
        if self.statusCode != 200 or not self.success:
            raise ValueError("Unsuccessful Jobicy response.")
        return self


class AppliedFilters(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    count: int
    geo: str | None = None
    industry: str | None = None
    cursor: Cursor | None = Field(default=None, repr=False)
    tag: str | None = None


class FeedPage(ApiResponse):
    documentationUrl: str = Field(min_length=1, max_length=2048)
    jobCount: Annotated[int, Field(ge=0, le=100)]
    lastUpdate: str = Field(max_length=64)
    nextCursor: Cursor | None = Field(repr=False)
    hasMore: bool
    appliedFilters: AppliedFilters = Field(repr=False)
    jobs: list[Any] = Field(max_length=100, repr=False)

    @model_validator(mode="after")
    def check_page(self) -> Self:
        if self.jobCount != len(self.jobs) or self.hasMore != (self.nextCursor is not None):
            raise ValueError("Inconsistent Jobicy pagination.")
        if not self.jobs and self.hasMore:
            raise ValueError("Empty continuation page.")
        return self


class IncomingJob(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, hide_input_in_errors=True)
    id: JobId
    url: str = Field(min_length=1, max_length=2083)
    jobTitle: str = Field(min_length=1, max_length=500)
    companyName: str = Field(default="", max_length=500)
    jobGeo: str | None = Field(default=None, max_length=500)
    jobLevel: str | None = Field(default=None, max_length=150)
    jobType: list[Annotated[str, Field(max_length=100)]] | None = Field(default=None, max_length=20)
    jobIndustry: list[Annotated[str, Field(max_length=150)]] | None = Field(
        default=None, max_length=30
    )
    jobDescription: str | None = Field(default=None, repr=False)
    jobExcerpt: str | None = Field(default=None, repr=False)
    pubDate: str | None = Field(default=None, max_length=64)


class Salary(ContractModel):
    minimum: NonNegativeFloat | None = None
    maximum: NonNegativeFloat | None = None
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")] | None = None
    period: Literal["hourly", "daily", "weekly", "monthly", "yearly"] | None = None

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("Inconsistent salary range.")
        return self


class ListingMetadata(ContractModel):
    geography: str | None
    industries: tuple[str, ...]
    employment_labels: tuple[str, ...]
    employment_types: tuple[EmploymentType, ...]
    seniority: str | None
    salary: Salary | None


class FeedListing(ContractModel):
    job: CanonicalJob = Field(repr=False)
    metadata: ListingMetadata
    queries: tuple[FeedQuery, ...] = ()
    warnings: tuple[str, ...] = ()


class GeographyAssessment(ContractModel):
    status: Compatibility
    reason: Literal[
        "worldwide",
        "country",
        "region",
        "different_country",
        "missing_geography",
        "ambiguous_geography",
        "explicit_restriction",
        "conflicting_geography",
    ]


class QueryResult(ContractModel):
    query: FeedQuery
    outcome: Outcome
    status: ProviderStatus
    stats: FetchStats
    api_version: ApiVersion | None
    retrieved_at: UtcDatetime | None
    warnings: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return self.outcome in (Outcome.COMPLETE, Outcome.EMPTY)


class StatusEntry(ContractModel):
    id: JobId
    status: ListingState
    checked_at: UtcDatetime | None


class IncomingStatus(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, hide_input_in_errors=True)
    id: JobId
    status: ListingState


class StatusPage(ApiResponse):
    checkedAt: str = Field(max_length=64)
    count: Annotated[int, Field(ge=0, le=100)]
    jobs: list[IncomingStatus] = Field(max_length=100)


class AvailabilityResult(ContractModel):
    entries: tuple[StatusEntry, ...]
    unchecked_ids: tuple[JobId, ...]
    failed_ids: tuple[JobId, ...] = ()
    outcome: Outcome
    attempts: NonNegativeInt
    batches: NonNegativeInt
    elapsed_seconds: NonNegativeFloat


class LocationTerm(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    geoID: JobId
    geoName: str = Field(min_length=1, max_length=150)
    geoSlug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")


class IndustryTerm(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    industryID: JobId
    industryName: str = Field(min_length=1, max_length=150)
    industrySlug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")


class FeedDiscovery(ContractModel):
    listings: tuple[FeedListing, ...] = Field(repr=False)
    eligible: tuple[FeedListing, ...] = Field(repr=False)
    queries: tuple[QueryResult, ...]
    geography: dict[str, GeographyAssessment]
    rejected: NonNegativeInt
    unverifiable: NonNegativeInt
    duplicates: NonNegativeInt
    filter_counts: dict[str, NonNegativeInt]
    filters: SearchFilters | None = Field(exclude=True, repr=False)
    availability: AvailabilityResult | None
    attempts: NonNegativeInt
    paced_seconds: NonNegativeFloat
    normalization_seconds: NonNegativeFloat
    dedup_seconds: NonNegativeFloat
    filter_seconds: NonNegativeFloat
    elapsed_seconds: NonNegativeFloat

    @property
    def active_listings(self) -> tuple[FeedListing, ...]:
        active = (
            {str(row.id) for row in self.availability.entries if row.status == "active"}
            if self.availability
            else set()
        )
        return tuple(row for row in self.eligible if row.job.external_id in active)

    @property
    def jobs(self) -> tuple[CanonicalJob, ...]:
        return tuple(row.job for row in self.eligible)
