import re
from datetime import date
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import ApplicationUrl, Text

ProviderName = Literal["lever", "greenhouse"]
BoardId = Annotated[str, Field(strict=True, pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
MAX_CATALOG_BYTES = 128 * 1024
DEFAULT_CATALOG = Path(__file__).resolve().parents[3] / "configs/job_boards.json"
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", re.ASCII)


class Board(ContractModel):
    id: BoardId
    company: Annotated[Text, Field(max_length=120)]
    provider: ProviderName
    slug: Annotated[str, Field(strict=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]
    instance: Literal["global", "eu"] | None = None
    careers_url: ApplicationUrl
    enabled: Annotated[bool, Field(strict=True)] = False
    verification: Literal["unverified", "verified"] = "unverified"
    reviewed_on: date | None = None
    retrieval_permission: Literal["unresolved", "approved", "prohibited"] = "unresolved"
    processing_permission: Literal["unresolved", "approved", "prohibited"] = "unresolved"
    markets: tuple[Annotated[str, Field(pattern=r"^[A-Z]{2}$")], ...] = Field(
        default=(), max_length=20
    )
    references: tuple[ApplicationUrl, ...] = Field(default=(), max_length=8)

    @model_validator(mode="after")
    def check_board(self) -> Self:
        if (self.provider == "lever") != (self.instance is not None):
            raise ValueError("Provider instance is inconsistent.")
        if any(url.scheme != "https" for url in (self.careers_url, *self.references)):
            raise ValueError("Board references require HTTPS.")
        if self.verification == "verified" or "approved" in (
            self.retrieval_permission,
            self.processing_permission,
        ):
            if self.reviewed_on is None or not self.references:
                raise ValueError("Verification and approval require provenance.")
        return self


class BoardCatalog(ContractModel):
    version: Literal["1.0"] = "1.0"
    boards: tuple[Board, ...] = Field(max_length=100)

    @model_validator(mode="after")
    def unique_boards(self) -> Self:
        ids = {board.id for board in self.boards}
        destinations = {(b.provider, b.instance, b.slug.casefold()) for b in self.boards}
        if len(ids) != len(self.boards) or len(destinations) != len(self.boards):
            raise ValueError("Board identifiers and destinations must be unique.")
        return self

    def select(self, identifier: str) -> Board:
        for board in self.boards:
            if board.id == identifier:
                return board
        raise ValueError("Unknown board identifier.")


class FetchLimits(ContractModel):
    max_boards: Annotated[int, Field(strict=True, ge=1, le=40)] = 8
    page_size: Annotated[int, Field(strict=True, ge=1, le=100)] = 50
    max_pages: Annotated[int, Field(strict=True, ge=1, le=20)] = 5
    max_board_records: Annotated[int, Field(strict=True, ge=1, le=2000)] = 250
    max_records: Annotated[int, Field(strict=True, ge=1, le=5000)] = 1000
    max_attempts: Annotated[int, Field(strict=True, ge=1, le=100)] = 24
    max_response_bytes: Annotated[int, Field(strict=True, ge=128, le=16_777_216)] = 4_194_304
    max_description_chars: Annotated[int, Field(strict=True, ge=32, le=50_000)] = 20_000
    deadline_seconds: Annotated[float, Field(strict=True, gt=0, le=120)] = 30
    connect_timeout: Annotated[float, Field(strict=True, gt=0, le=20)] = 4
    read_timeout: Annotated[float, Field(strict=True, gt=0, le=30)] = 8
    pacing: Annotated[float, Field(strict=True, ge=0, le=5)] = 0.25
    retries: Annotated[int, Field(strict=True, ge=0, le=2)] = 2
    retry_after_max: Annotated[float, Field(strict=True, ge=0, le=30)] = 5


def load_board_catalog(path: Path = DEFAULT_CATALOG) -> BoardCatalog:
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_CATALOG_BYTES + 1)
        if len(data) > MAX_CATALOG_BYTES:
            raise ValueError
        return BoardCatalog.model_validate_json(data)
    except (OSError, ValueError):
        raise ValueError("Invalid or unavailable board catalog.") from None
