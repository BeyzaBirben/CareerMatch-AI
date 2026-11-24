import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, ValidationInfo, field_validator, model_validator
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel

MODEL_NAME = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
PROJECT_ROOT = Path(__file__).resolve().parents[4]
MODEL_ROOT = PROJECT_ROOT / "artifacts/embeddings/models"
Revision = Annotated[str, Field(pattern=r"^[a-f0-9]{40}$")]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class EmbeddingConfig(ContractModel):
    model_name: Literal["intfloat/multilingual-e5-small"] = MODEL_NAME
    model_revision: Revision = MODEL_REVISION
    model_directory: Path | None = Field(default=None, repr=False, exclude=True)
    device: Literal["cpu", "cuda"] = "cpu"
    embedding_dimension: Literal[384] = 384
    batch_size: Annotated[int, Field(strict=True, ge=1, le=64)] = 16
    normalize_embeddings: Literal[True] = True
    max_sequence_length: Annotated[int, Field(strict=True, ge=16, le=512)] = 512
    chunk_token_limit: Annotated[int, Field(strict=True, ge=4, le=508)] = 384
    chunk_overlap_tokens: Annotated[int, Field(strict=True, ge=0, le=256)] = 32
    max_chunks_per_document: Annotated[int, Field(strict=True, ge=1, le=256)] = 64
    max_jobs: Annotated[int, Field(strict=True, ge=1, le=10_000)] = 5_000
    max_total_chunks: Annotated[int, Field(strict=True, ge=1, le=100_000)] = 10_000
    max_text_characters: Annotated[int, Field(strict=True, ge=1, le=1_000_000)] = 100_000
    max_total_characters: Annotated[int, Field(strict=True, ge=1, le=50_000_000)] = 10_000_000
    cache_enabled: bool = Field(default=True, strict=True)
    cache_capacity: Annotated[int, Field(strict=True, ge=1, le=10_000)] = 2_000
    cpu_threads: Annotated[int, Field(strict=True, ge=1, le=16)] = 4
    preprocessing_version: Literal["semantic_nfc_contacts_v1"] = "semantic_nfc_contacts_v1"
    aggregation: Literal["normalized_chunk_mean_v1"] = "normalized_chunk_mean_v1"

    @field_validator("embedding_dimension", "normalize_embeddings", mode="before")
    @classmethod
    def strict_fixed_values(cls, value: object, info: ValidationInfo) -> object:
        valid = (
            (type(value) is int and value == 384)
            if info.field_name == "embedding_dimension"
            else value is True
        )
        if not valid:
            raise PydanticCustomError("embedding_config", "Invalid fixed model setting.")
        return value

    @model_validator(mode="after")
    def consistent_limits(self) -> Self:
        if (
            self.chunk_overlap_tokens >= self.chunk_token_limit
            or self.chunk_token_limit + 4 > self.max_sequence_length
            or self.max_total_chunks < self.max_chunks_per_document
            or self.max_total_characters < self.max_text_characters
        ):
            raise PydanticCustomError("embedding_config", "Contradictory embedding limits.")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(
            json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
