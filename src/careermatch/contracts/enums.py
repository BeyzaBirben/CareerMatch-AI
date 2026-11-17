from enum import StrEnum


class WorkMode(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"
    UNKNOWN = "unknown"


class SourceState(StrEnum):
    LIVE = "live"
    CACHED = "cached"
    DEMO = "demo"
    DATASET = "dataset"


class DescriptionQuality(StrEnum):
    FULL = "full"
    SNIPPET = "snippet"
    MISSING = "missing"


class CVFileType(StrEnum):
    PDF = "pdf"
    DOCX = "docx"


class ProviderStatusCode(StrEnum):
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    UNAVAILABLE = "unavailable"
    AUTHENTICATION_ERROR = "authentication_error"
    RATE_LIMITED = "rate_limited"
    ERROR = "error"


class ProviderErrorCode(StrEnum):
    PARTIAL_RESULTS = "PARTIAL_RESULTS"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    RATE_LIMITED = "RATE_LIMITED"
    UPSTREAM_ERROR = "UPSTREAM_ERROR"


class EvidenceField(StrEnum):
    SKILL = "skill"
    ROLE = "role"
    EXPERIENCE = "experience"
    EDUCATION = "education"
