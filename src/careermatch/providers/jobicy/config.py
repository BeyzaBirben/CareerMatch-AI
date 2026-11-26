from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from careermatch.contracts.base import ContractModel
from careermatch.providers.config import MAX_CATALOG_BYTES, FetchLimits

DEFAULT_CONFIG = Path(__file__).resolve().parents[4] / "configs/jobicy.json"
STATUS_BATCH_SIZE = 100
MAX_STATUS_IDS = 5000
Geography = Literal["turkiye", "anywhere", "emea", "europe", "usa", "apac"]
Industry = Literal["engineering", "data-science"]
JobId = Annotated[int, Field(strict=True, ge=1, le=9007199254740991)]
Cursor = Annotated[str, Field(strict=True, min_length=1, max_length=4096, pattern=r"^[ -~]+$")]
Taxonomy = Literal["locations", "industries"]


class FeedQuery(ContractModel):
    geo: Geography
    industry: Industry = "engineering"
    count: Annotated[int, Field(strict=True, ge=1, le=100)] = 100


class FeedRequest(ContractModel):
    query: FeedQuery
    cursor: Cursor | None = Field(default=None, repr=False)


class StatusRequest(ContractModel):
    ids: tuple[JobId, ...] = Field(min_length=1, max_length=STATUS_BATCH_SIZE)


class TaxonomyRequest(ContractModel):
    kind: Taxonomy


JobicyRequest = FeedRequest | StatusRequest | TaxonomyRequest
TURKEY_TECH = tuple(FeedQuery(geo=geo) for geo in ("turkiye", "anywhere", "emea"))


class JobicyLimits(FetchLimits):
    page_size: Annotated[int, Field(strict=True, ge=1, le=100)] = 100
    max_pages: Annotated[int, Field(strict=True, ge=1, le=20)] = 2
    max_attempts: Annotated[int, Field(strict=True, ge=1, le=100)] = 18
    pacing: Annotated[float, Field(strict=True, ge=1, le=5)] = 1.1
    deadline_seconds: Annotated[float, Field(strict=True, gt=0, le=120)] = 60
    retry_after_max: Annotated[float, Field(strict=True, ge=0, le=120)] = 60


class JobicyConfig(ContractModel):
    version: Literal["1.0"] = "1.0"
    enabled: Annotated[bool, Field(strict=True)] = True
    access: Literal["public"] = "public"
    taxonomy_snapshot: Literal["2026-11-25"] = "2026-11-25"
    max_queries: Annotated[int, Field(strict=True, ge=1, le=6)] = 6
    limits: JobicyLimits = Field(default_factory=JobicyLimits)


def load_jobicy_config(path: Path = DEFAULT_CONFIG) -> JobicyConfig:
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_CATALOG_BYTES + 1)
        if len(data) <= MAX_CATALOG_BYTES:
            return JobicyConfig.model_validate_json(data)
    except (OSError, ValueError):
        pass
    raise ValueError("Invalid or unavailable Jobicy configuration.")
