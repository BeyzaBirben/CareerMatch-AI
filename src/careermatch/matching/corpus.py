import hashlib
import json
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel
from careermatch.matching.exceptions import MatchingError, MatchingErrorCode
from careermatch.matching.models import CorpusMetadata, MatchingLimits
from careermatch.matching.preprocessing import prepare_text


class TrainingCorpus(ContractModel):
    corpus_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
    source: Literal["synthetic", "approved_local"]
    split: Literal["train"]
    approved: Literal[True]
    documents: tuple[str, ...] = Field(min_length=1, max_length=50_000, repr=False, exclude=True)

    @field_validator("approved", mode="before")
    @classmethod
    def require_explicit_approval(cls, value: object) -> bool:
        if value is not True:
            raise PydanticCustomError("corpus_approval", "Explicit corpus approval is required.")
        return True


def validated_texts(
    texts: tuple[str, ...] | list[str],
    limits: MatchingLimits,
    maximum: int,
) -> tuple[str, ...]:
    if not isinstance(texts, (tuple, list)):
        raise MatchingError(MatchingErrorCode.INVALID_INPUT)
    if len(texts) > maximum:
        raise MatchingError(MatchingErrorCode.RESOURCE_LIMIT)
    total = 0
    for text in texts:
        if not isinstance(text, str):
            raise MatchingError(MatchingErrorCode.INVALID_INPUT)
        total += len(text)
        if len(text) > limits.max_text_characters or total > limits.max_total_characters:
            raise MatchingError(MatchingErrorCode.RESOURCE_LIMIT)
    return tuple(texts)


def prepare_corpus(
    corpus: TrainingCorpus,
    limits: MatchingLimits,
    *,
    casing: str,
) -> tuple[tuple[str, ...], CorpusMetadata]:
    try:
        corpus = TrainingCorpus.model_validate(corpus)
    except (ValueError, TypeError):
        raise MatchingError(MatchingErrorCode.INVALID_CORPUS) from None
    documents = validated_texts(corpus.documents, limits, limits.max_training_documents)
    normalized = tuple(prepare_text(value, casing=casing) for value in documents)
    nonempty = sum(bool(value) for value in normalized)
    if not nonempty:
        raise MatchingError(MatchingErrorCode.EMPTY_VOCABULARY)
    fingerprint = hashlib.sha256(
        json.dumps(sorted(normalized), ensure_ascii=True, separators=(",", ":")).encode()
    ).hexdigest()
    metadata = CorpusMetadata(
        corpus_id=corpus.corpus_id,
        source=corpus.source,
        document_count=len(documents),
        nonempty_document_count=nonempty,
        fingerprint=fingerprint,
    )
    return normalized, metadata
