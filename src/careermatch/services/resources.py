from threading import RLock
from time import perf_counter

from careermatch.matching.corpus import load_approved_training_corpus
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.backend import EmbeddingBackend
from careermatch.matching.exceptions import MatchingError, MatchingErrorCode
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.hybrid.config import HybridRankingConfig, Weights
from careermatch.matching.hybrid.interpretation_cache import JobInterpretationCache
from careermatch.matching.persistence import DEFAULT_ARTIFACT_ROOT, load_baseline
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.services.models import Language
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.repository import JobRepository

BASELINE_ID = "16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821"

CORPUS_ID = "a75a89cfed068e307cac311b733351faae07ad7ce559e2b9466286b14c463c4a"
RESEARCH_WEIGHTS = Weights(retrieval=0.40, skills=0.40, experience=0.15, role=0.05)


class ModelResources:
    def __init__(
        self,
        repo: JobRepository,
        *,
        demo_backend: EmbeddingBackend | None = None,
        profile: str = "legacy",
        weights: Weights | None = None,
        interpretation_cache: JobInterpretationCache | None = None,
    ):
        if profile not in ("legacy", "experimental-1.1.0", "experimental-1.2.0"):
            raise ValueError("Unknown matching profile")
        self.profile = profile
        selected = Weights() if profile == "legacy" else RESEARCH_WEIGHTS
        self.weights = selected if weights is None else Weights.model_validate(weights)
        self.weights_source = "named_default"
        if weights is not None:
            self.weights_source = "explicit_selected" if self.weights == selected else "custom"
        if profile == "legacy" and self.weights != selected:
            raise ValueError("Legacy profile uses its reference weights")
        if demo_backend is not None and repo.db.config.mode != "demo":
            raise ValueError("Injected encoders require isolated demo storage.")
        self.cache = SQLiteJobCache(repo)
        self.interpretation_cache = (
            interpretation_cache
            if interpretation_cache is not None
            else JobInterpretationCache()
        )
        self._backend = demo_backend
        self.lock = RLock()
        self.reset()

    def invalidate_source(self, provider: str, *, reason: str = "permission_revoked") -> int:
        with self.lock:
            return self.interpretation_cache.invalidate_source(provider, reason=reason)

    def reset(self) -> None:
        with self.lock:
            self._baseline = None
            self._encoder = None
            self._rankers = {}
            self.interpretation_cache.clear(reason="resource_reset")

    def ranker(
        self,
        language: Language,
        counts: dict[str, int],
        times: dict[str, float],
        ids: dict[str, str],
    ) -> HybridRanker:
        with self.lock:
            if self._baseline is None:
                start = perf_counter()
                path = DEFAULT_ARTIFACT_ROOT / (BASELINE_ID + ".json")
                counts["tfidf_initializations"] += 1
                try:
                    path.lstat()
                except FileNotFoundError:
                    corpus = load_approved_training_corpus()
                    counts["tfidf_fits"] += 1
                    baseline = TfidfBaseline().fit(corpus)
                    mismatch = MatchingErrorCode.INCOMPATIBLE_VERSION
                else:
                    baseline = load_baseline(path, trusted_root=DEFAULT_ARTIFACT_ROOT)
                    mismatch = MatchingErrorCode.INVALID_ARTIFACT
                if baseline.metadata.corpus.fingerprint != CORPUS_ID:
                    raise MatchingError(MatchingErrorCode.INVALID_CORPUS)
                if baseline.metadata.model_id != BASELINE_ID:
                    raise MatchingError(mismatch)
                self._baseline = baseline
                times["tfidf_initialization"] = perf_counter() - start
            if self._encoder is None:
                start = perf_counter()
                counts["encoder_initializations"] += 1
                counts["e5_initializations"] += int(self._backend is None)
                self._encoder = SemanticEncoder(backend=self._backend, batch_cache=self.cache)
                times["encoder_initialization"] = perf_counter() - start
            if language not in self._rankers:
                ranker_type = HybridRanker
                if self.profile != "legacy":
                    from careermatch.matching.hybrid.enhanced import EnhancedRanker

                    ranker_type = EnhancedRanker
                    if self.profile == "experimental-1.2.0":
                        from careermatch.matching.hybrid.revised import RevisedRanker

                        ranker_type = RevisedRanker
                self._rankers[language] = ranker_type(
                    self._baseline,
                    self._encoder,
                    HybridRankingConfig(language=language, weights=self.weights),
                    interpretation_cache=self.interpretation_cache,
                )
            ids.update(
                matching_profile=self.profile,
                weights_source=self.weights_source,
                tfidf=self._baseline.metadata.model_id,
                corpus=self._baseline.metadata.corpus.fingerprint,
                semantic=self._encoder.model_id,
                backend="local_e5" if self._encoder.real_model else "demo",
                revision=self._encoder.config.model_revision,
            )
            return self._rankers[language]
