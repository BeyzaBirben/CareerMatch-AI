from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import PositiveInt, Text, UnitScore
from careermatch.schemas import CanonicalJob, RankedJob

DocumentFrequency = (
    Annotated[int, Field(strict=True, ge=1)] | Annotated[float, Field(strict=True, gt=0, le=1)]
)
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class TfidfConfig(ContractModel):
    ngram_range: tuple[Annotated[int, Field(strict=True, ge=1, le=3)], ...] = (1, 2)
    min_df: DocumentFrequency = 1
    max_df: DocumentFrequency = 1.0
    max_features: Annotated[int, Field(strict=True, ge=1, le=100_000)] = 20_000
    sublinear_tf: bool = Field(default=True, strict=True)
    norm: Literal["l2"] = "l2"
    casing: Literal["unicode", "turkish"] = "unicode"

    @model_validator(mode="after")
    def valid_ngrams(self) -> Self:
        if len(self.ngram_range) != 2 or self.ngram_range[0] > self.ngram_range[1]:
            raise PydanticCustomError("tfidf_config", "Invalid n-gram range.")
        if type(self.min_df) is type(self.max_df) and self.min_df > self.max_df:
            raise PydanticCustomError("tfidf_config", "Contradictory document frequency bounds.")
        return self


class MatchingLimits(ContractModel):
    max_training_documents: Annotated[int, Field(strict=True, ge=1, le=50_000)] = 10_000
    max_jobs: Annotated[int, Field(strict=True, ge=1, le=20_000)] = 5_000
    max_text_characters: Annotated[int, Field(strict=True, ge=1, le=1_000_000)] = 100_000
    max_total_characters: Annotated[int, Field(strict=True, ge=1, le=50_000_000)] = 10_000_000
    max_explanation_terms: Annotated[int, Field(strict=True, ge=0, le=10)] = 5


class CorpusMetadata(ContractModel):
    corpus_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
    source: Literal["synthetic", "approved_local"]
    split: Literal["train"] = "train"
    document_count: PositiveInt
    nonempty_document_count: PositiveInt
    fingerprint: Digest


class ModelMetadata(ContractModel):
    format_version: Literal["1.0"] = "1.0"
    preprocessing_version: Literal["technical_tokens_v1"] = "technical_tokens_v1"
    method: Literal["tfidf_word_v1"] = "tfidf_word_v1"
    model_id: Digest
    vocabulary_size: Annotated[int, Field(strict=True, ge=1, le=100_000)]
    corpus: CorpusMetadata
    dependencies: dict[Literal["scikit-learn", "numpy", "scipy"], str]


class MatchWarning(StrEnum):
    CANDIDATE_ZERO_VECTOR = "CANDIDATE_ZERO_VECTOR"
    JOB_ZERO_VECTOR = "JOB_ZERO_VECTOR"
    TITLE_ONLY = "TITLE_ONLY_JOB"
    SNIPPET = "SNIPPET_JOB_DESCRIPTION"


class LexicalContribution(ContractModel):
    term: Text
    contribution: UnitScore


class BaselineMatch(ContractModel):
    job: CanonicalJob
    rank: PositiveInt
    cosine_similarity: UnitScore
    method: Literal["tfidf_word_v1"] = "tfidf_word_v1"
    model_id: Digest
    lexical_overlap: tuple[LexicalContribution, ...] = Field(default=(), max_length=10)
    warnings: tuple[MatchWarning, ...] = ()
    reason_codes: tuple[Literal["TFIDF_BASELINE_ONLY", "NO_SHARED_LEXICAL_FEATURES"], ...] = (
        "TFIDF_BASELINE_ONLY",
    )
    score_interpretation: Literal["lexical_similarity_not_hiring_probability"] = (
        "lexical_similarity_not_hiring_probability"
    )

    @property
    def job_identity(self) -> str:
        return self.job.identity

    def to_ranked_job(self) -> RankedJob:
        return RankedJob(
            job=self.job,
            rank=self.rank,
            final_score=self.cosine_similarity,
            reason_codes=self.reason_codes,
            explanation="TF-IDF lexical similarity; not a hiring probability.",
        )
