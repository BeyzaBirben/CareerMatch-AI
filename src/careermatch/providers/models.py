from enum import StrEnum

from pydantic import Field

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import NonNegativeFloat, NonNegativeInt, UtcDatetime
from careermatch.providers.config import Board, ProviderName
from careermatch.schemas import CanonicalJob, ProviderStatus, SearchFilters


class Outcome(StrEnum):
    COMPLETE = "complete"
    EMPTY = "empty"
    DISABLED = "disabled"
    UNVERIFIED = "unverified"
    PERMISSION_REQUIRED = "permission_required"
    INVALID_CONFIGURATION = "invalid_configuration"
    UNSUPPORTED = "unsupported"
    NOT_FOUND = "not_found"
    BAD_REQUEST = "bad_request"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    REPEATED_CURSOR = "repeated_cursor"
    UNAUTHORIZED = "unauthorized"
    FORBIDDEN = "forbidden"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"
    DEADLINE = "deadline"
    UPSTREAM = "upstream_failure"
    INVALID_RESPONSE = "invalid_response"
    REDIRECT = "redirect_rejected"
    RESPONSE_LIMIT = "response_limit"
    ATTEMPT_LIMIT = "attempt_limit"
    RECORD_LIMIT = "record_limit"
    PAGE_LIMIT = "page_limit"
    REPEATED_PAGE = "repeated_page"
    INVALID_RECORDS = "invalid_records"
    PROVIDER_FILTERED = "provider_filtered"


class ProviderFailure(Exception):
    def __init__(self, outcome: Outcome) -> None:
        super().__init__(outcome.value)
        self.outcome = outcome


class Capabilities(ContractModel):
    provider: ProviderName
    pagination: bool
    published_board: bool = True


class FetchStats(ContractModel):
    attempts: NonNegativeInt = 0
    pages: NonNegativeInt = 0
    raw_records: NonNegativeInt = 0
    processed_records: NonNegativeInt = 0
    normalized: NonNegativeInt = 0
    invalid: NonNegativeInt = 0
    duplicates: NonNegativeInt = 0
    elapsed_seconds: NonNegativeFloat = 0
    http_status: int | None = Field(default=None, ge=100, le=599)


class BoardResult(ContractModel):
    board: Board
    outcome: Outcome
    status: ProviderStatus
    jobs: tuple[CanonicalJob, ...] = Field(default=(), repr=False)
    retrieved_at: UtcDatetime | None = None
    stats: FetchStats = Field(default_factory=FetchStats)
    warnings: tuple[str, ...] = ()

    @property
    def complete(self) -> bool:
        return self.outcome in (Outcome.COMPLETE, Outcome.EMPTY)


class DiscoveryResult(ContractModel):
    jobs: tuple[CanonicalJob, ...] = Field(repr=False)
    boards: tuple[BoardResult, ...]
    duplicates: NonNegativeInt
    rejected: NonNegativeInt
    unverifiable: NonNegativeInt
    result_limit_exclusions: NonNegativeInt
    filters: SearchFilters | None = Field(repr=False, exclude=True)
