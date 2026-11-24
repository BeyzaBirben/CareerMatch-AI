import math
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import PositiveInt, UnitScore
from careermatch.matching.embeddings.config import Digest, Revision
from careermatch.schemas import CanonicalJob, RankedJob

RawCosine = Annotated[float, Field(strict=True, ge=-1, le=1)]


class SemanticWarning(StrEnum):
    TITLE_ONLY = "TITLE_ONLY_JOB"
    SNIPPET = "SNIPPET_JOB_DESCRIPTION"
    LONG_DOCUMENT = "LONG_DOCUMENT_CHUNKED"


class SemanticMatch(ContractModel):
    job: CanonicalJob
    rank: PositiveInt
    raw_cosine_similarity: RawCosine
    normalized_semantic_score: UnitScore
    model_id: Digest
    model_revision: Revision
    method: Literal["multilingual_e5_small_v1"] = "multilingual_e5_small_v1"
    warnings: tuple[SemanticWarning, ...] = ()
    reason_codes: tuple[Literal["SEMANTIC_MATCH_ONLY"], ...] = ("SEMANTIC_MATCH_ONLY",)
    score_interpretation: Literal["affine_cosine_not_hiring_probability"] = (
        "affine_cosine_not_hiring_probability"
    )

    @model_validator(mode="after")
    def consistent_score(self) -> Self:
        if not math.isclose(
            self.normalized_semantic_score, (self.raw_cosine_similarity + 1) / 2, abs_tol=1e-7
        ):
            raise PydanticCustomError("semantic_score", "Inconsistent score transformation.")
        return self

    @property
    def job_identity(self) -> str:
        return self.job.identity

    @property
    def cosine_similarity(self) -> float:
        return self.raw_cosine_similarity

    def to_ranked_job(self) -> RankedJob:
        return RankedJob(
            job=self.job,
            rank=self.rank,
            final_score=self.normalized_semantic_score,
            semantic_score=self.normalized_semantic_score,
            reason_codes=self.reason_codes,
            explanation="Local E5 semantic cosine only; not a hiring probability.",
        )
