from threading import RLock
from time import perf_counter

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.backend import EmbeddingBackend
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.hybrid.config import HybridRankingConfig, Weights
from careermatch.matching.persistence import DEFAULT_ARTIFACT_ROOT, load_baseline
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.services.models import Language
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.repository import JobRepository

BASELINE_ID = "16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821"


class ModelResources:
    def __init__(
        self,
        repo: JobRepository,
        *,
        demo_backend: EmbeddingBackend | None = None,
        profile: str = "legacy",
        weights: Weights | None = None,
    ):
        if profile not in ("legacy", "experimental-1.1.0", "experimental-1.2.0"):
            raise ValueError("Unknown matching profile")
        self.profile = profile
        if profile == "experimental-1.2.0" and weights is None:
            weights = Weights(retrieval=0.40, skills=0.40, experience=0.15, role=0.05)
        self.weights = Weights.model_validate(weights) if weights is not None else Weights()
        if profile == "legacy" and self.weights != Weights():
            raise ValueError("Legacy profile uses its reference weights")
        if demo_backend is not None and repo.db.config.mode != "demo":
            raise ValueError("Injected encoders require isolated demo storage.")
        self.cache = SQLiteJobCache(repo)
        self._backend = demo_backend
        self.lock = RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self._baseline = None
            self._encoder = None
            self._rankers = {}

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
                if path.exists():
                    baseline = load_baseline(path)
                    if baseline.metadata.model_id != BASELINE_ID:
                        raise ValueError("Incompatible lexical artifact.")
                else:
                    corpus, _, _ = load_evaluation_fixtures()
                    counts["tfidf_fits"] += 1
                    baseline = TfidfBaseline().fit(corpus)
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
                )
            ids.update(
                matching_profile=self.profile,
                tfidf=self._baseline.metadata.model_id,
                corpus=self._baseline.metadata.corpus.fingerprint,
                semantic=self._encoder.model_id,
                backend="local_e5" if self._encoder.real_model else "demo",
                revision=self._encoder.config.model_revision,
            )
            return self._rankers[language]
