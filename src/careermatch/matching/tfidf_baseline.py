import hashlib
import json
import math
from collections.abc import Mapping
from importlib.metadata import version
from types import MappingProxyType
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer

from careermatch.matching.corpus import TrainingCorpus, prepare_corpus, validated_texts
from careermatch.matching.exceptions import MatchingError, MatchingErrorCode
from careermatch.matching.models import MatchingLimits, ModelMetadata, TfidfConfig
from careermatch.matching.preprocessing import TechnicalTokenizer

DEPENDENCIES = ("scikit-learn", "numpy", "scipy")


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def state_digest(state: dict[str, Any]) -> str:
    value = {
        **state,
        "metadata": {key: item for key, item in state["metadata"].items() if key != "model_id"},
    }
    return hashlib.sha256(canonical_json(value)).hexdigest()


class TfidfBaseline:
    def __init__(
        self,
        config: TfidfConfig | None = None,
        *,
        limits: MatchingLimits | None = None,
    ) -> None:
        try:
            self._config = TfidfConfig.model_validate(
                config if config is not None else TfidfConfig()
            )
            self._limits = MatchingLimits.model_validate(
                limits if limits is not None else MatchingLimits()
            )
        except (ValueError, TypeError):
            raise MatchingError(MatchingErrorCode.INVALID_CONFIG) from None
        self._vectorizer: TfidfVectorizer | None = None
        self._metadata: ModelMetadata | None = None

    @property
    def config(self) -> TfidfConfig:
        return self._config

    @property
    def limits(self) -> MatchingLimits:
        return self._limits

    def _new_vectorizer(self, vocabulary: dict[str, int] | None = None) -> TfidfVectorizer:
        return TfidfVectorizer(
            tokenizer=TechnicalTokenizer(self.config.casing),
            token_pattern=None,
            lowercase=False,
            ngram_range=self.config.ngram_range,
            min_df=self.config.min_df,
            max_df=self.config.max_df,
            max_features=self.config.max_features,
            sublinear_tf=self.config.sublinear_tf,
            norm=self.config.norm,
            smooth_idf=True,
            dtype=np.float64,
            vocabulary=vocabulary,
        )

    @property
    def metadata(self) -> ModelMetadata:
        if self._metadata is None:
            raise MatchingError(MatchingErrorCode.NOT_FITTED)
        return self._metadata

    @property
    def vocabulary(self) -> Mapping[str, int]:
        self._check_state()
        return MappingProxyType(dict(self._vectorizer.vocabulary_))

    @property
    def idf(self) -> np.ndarray:
        self._check_state()
        return self._vectorizer.idf_.copy()

    def fit(self, corpus: TrainingCorpus) -> "TfidfBaseline":
        if self._vectorizer is not None:
            raise MatchingError(MatchingErrorCode.ALREADY_FITTED)
        documents, metadata = prepare_corpus(corpus, self.limits, casing=self.config.casing)
        minimum = (
            self.config.min_df
            if type(self.config.min_df) is int
            else (self.config.min_df * len(documents))
        )
        maximum = (
            self.config.max_df
            if type(self.config.max_df) is int
            else (self.config.max_df * len(documents))
        )
        if minimum > maximum:
            raise MatchingError(MatchingErrorCode.INVALID_CONFIG)
        vectorizer = self._new_vectorizer()
        try:
            vectorizer.fit(documents)
        except ValueError:
            raise MatchingError(MatchingErrorCode.EMPTY_VOCABULARY) from None
        self._vectorizer = vectorizer
        raw = {
            "format_version": "1.0",
            "preprocessing_version": "technical_tokens_v1",
            "method": "tfidf_word_v1",
            "model_id": "0" * 64,
            "vocabulary_size": len(vectorizer.vocabulary_),
            "corpus": metadata.model_dump(),
            "dependencies": {name: version(name) for name in DEPENDENCIES},
        }
        self._metadata = ModelMetadata.model_validate(raw)
        raw["model_id"] = state_digest(self.export_state())
        self._metadata = ModelMetadata.model_validate(raw)
        return self

    def _check_state(self) -> None:
        if self._vectorizer is None:
            raise MatchingError(MatchingErrorCode.NOT_FITTED)
        try:
            vocabulary = self._vectorizer.vocabulary_
            idf = self._vectorizer.idf_
            if (
                not vocabulary
                or len(vocabulary) != self.metadata.vocabulary_size
                or set(vocabulary.values()) != set(range(len(vocabulary)))
                or idf.shape != (len(vocabulary),)
                or not np.isfinite(idf).all()
                or np.any(idf < 1)
                or np.any(idf > math.log(self.metadata.corpus.document_count + 1) + 1)
            ):
                raise MatchingError(MatchingErrorCode.INVALID_STATE)
        except (AttributeError, TypeError, ValueError):
            raise MatchingError(MatchingErrorCode.INVALID_STATE) from None

    def transform(self, texts: tuple[str, ...] | list[str]) -> csr_matrix:
        self._check_state()
        texts = validated_texts(texts, self.limits, max(self.limits.max_jobs, 1))
        if not texts:
            return csr_matrix((0, self.metadata.vocabulary_size), dtype=np.float64)
        try:
            result = csr_matrix(self._vectorizer.transform(texts))
        except (ValueError, TypeError, AttributeError):
            raise MatchingError(MatchingErrorCode.INVALID_STATE) from None
        if not np.isfinite(result.data).all():
            raise MatchingError(MatchingErrorCode.INVALID_STATE)
        return result

    def export_state(self) -> dict[str, Any]:
        self._check_state()
        vocabulary = sorted(self._vectorizer.vocabulary_, key=self._vectorizer.vocabulary_.get)
        return {
            "config": self.config.model_dump(),
            "limits": self.limits.model_dump(),
            "metadata": self.metadata.model_dump(),
            "vocabulary": vocabulary,
            "idf": self._vectorizer.idf_.tolist(),
        }
