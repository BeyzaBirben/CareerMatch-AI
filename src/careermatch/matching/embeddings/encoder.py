import hashlib
import json
from collections.abc import Callable, Sequence
from threading import RLock

import numpy as np

from careermatch.matching.embeddings.backend import EmbeddingBackend
from careermatch.matching.embeddings.cache import BatchJobCache, EncodedDocument, JobEmbeddingCache
from careermatch.matching.embeddings.chunking import DocumentChunks, chunk_document
from careermatch.matching.embeddings.config import EmbeddingConfig
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.matching.embeddings.model_loader import LocalE5Backend
from careermatch.matching.embeddings.preprocessing import job_passage
from careermatch.schemas import CandidateProfile, CanonicalJob


def unit_vectors(values: np.ndarray, *, rows: int, dimension: int = 384) -> np.ndarray:
    try:
        values = np.asarray(values)
        if (
            values.shape != (rows, dimension)
            or values.dtype.kind != "f"
            or not np.isfinite(values).all()
            or np.any(np.abs(values) > np.finfo(np.float32).max)
        ):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR)
        values = values.astype(np.float64)
        norms = np.linalg.norm(values, axis=1, keepdims=True)
        if np.any(norms <= 1e-12):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR)
        return (values / norms).astype(np.float32)
    except EmbeddingError:
        raise
    except (ValueError, TypeError):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR) from None


def validate_jobs(
    jobs: Sequence[CanonicalJob], config: EmbeddingConfig
) -> tuple[CanonicalJob, ...]:
    if not isinstance(jobs, (tuple, list)):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT)
    if len(jobs) > config.max_jobs:
        raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
    try:
        result = tuple(CanonicalJob.model_validate(job) for job in jobs)
    except (ValueError, TypeError):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT) from None
    if len({job.identity for job in result}) != len(result):
        raise EmbeddingError(EmbeddingErrorCode.DUPLICATE_JOBS)
    return result


class SemanticEncoder:
    def __init__(
        self,
        config: EmbeddingConfig | None = None,
        *,
        backend: EmbeddingBackend | None = None,
        cache: JobEmbeddingCache | None = None,
        batch_cache: BatchJobCache | None = None,
    ) -> None:
        try:
            self._config = EmbeddingConfig.model_validate(
                config if config is not None else EmbeddingConfig()
            )
        except (ValueError, TypeError):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_CONFIG) from None
        self._backend = backend if backend is not None else LocalE5Backend(self._config)
        if (
            self._backend.embedding_dimension != 384
            or self._backend.model_revision != self.config.model_revision
            or self._backend.max_sequence_length < self.config.max_sequence_length
            or self._backend.max_sequence_length > 512
        ):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        provenance = {
            "config": self.config.fingerprint,
            "backend": type(self._backend).__module__ + "." + type(self._backend).__qualname__,
            "real_model": isinstance(self._backend, LocalE5Backend),
            "dependencies": self._backend.runtime_versions
            if isinstance(self._backend, LocalE5Backend)
            else {},
        }
        self._identity = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
        self.cache = cache if cache is not None else JobEmbeddingCache(self.config.cache_capacity)
        self.batch_cache = batch_cache
        self._lock = RLock()

    @property
    def config(self) -> EmbeddingConfig:
        return self._config

    @property
    def model_id(self) -> str:
        return self._identity

    @property
    def real_model(self) -> bool:
        return isinstance(self._backend, LocalE5Backend)

    @property
    def runtime_versions(self) -> dict[str, str]:
        return self._backend.runtime_versions if self.real_model else {}

    def _encode_plans(
        self, plans: tuple[DocumentChunks, ...], on_batch: Callable[[], None] | None = None
    ) -> tuple[EncodedDocument, ...]:
        count = sum(len(plan.inputs) for plan in plans)
        if count > self.config.max_total_chunks:
            raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
        texts = [value for plan in plans for value in plan.inputs]
        if not texts:
            return ()
        batches = []
        try:
            with self._lock:
                for start in range(0, len(texts), self.config.batch_size):
                    batch = texts[start : start + self.config.batch_size]
                    if on_batch is not None:
                        on_batch()
                    values = self._backend.encode(batch, batch_size=self.config.batch_size)
                    batches.append(unit_vectors(values, rows=len(batch)))
        except EmbeddingError:
            raise
        except Exception:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR) from None
        vectors = np.concatenate(batches, axis=0)
        result, offset = [], 0
        for plan in plans:
            size = len(plan.inputs)
            pooled = vectors[offset : offset + size].astype(np.float64).mean(axis=0, keepdims=True)
            vector = unit_vectors(pooled, rows=1)[0]
            vector.flags.writeable = False
            result.append(EncodedDocument(vector, size))
            offset += size
        return tuple(result)

    def encode_candidate(self, candidate: CandidateProfile | str) -> EncodedDocument:
        try:
            text = (
                candidate
                if isinstance(candidate, str)
                else CandidateProfile.model_validate(candidate).clean_text
            )
        except (ValueError, TypeError):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT) from None
        plan = chunk_document(text, self._backend.tokenizer, self.config, kind="query")
        return self._encode_plans((plan,))[0]

    def encode_jobs(self, jobs: Sequence[CanonicalJob]) -> tuple[EncodedDocument, ...]:
        jobs = validate_jobs(jobs, self.config)
        if (
            sum(len(job.title) + len(job.description) + 1 for job in jobs)
            > self.config.max_total_characters
        ):
            raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
        if self.batch_cache is not None and self.config.cache_enabled:
            return self.batch_cache.prepare(self, jobs)
        return self._job_documents(jobs, self.config.cache_enabled)

    def _job_documents(
        self,
        jobs: tuple[CanonicalJob, ...],
        memory_cache: bool,
        on_batch: Callable[[], None] | None = None,
    ) -> tuple[EncodedDocument, ...]:
        documents, missing, keys, plans = {}, [], {}, []
        total_chunks = 0
        for position, job in enumerate(jobs):
            text = job_passage(job, self.config.max_text_characters)
            key = hashlib.sha256(
                json.dumps(
                    {
                        "job_identity": job.identity,
                        "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
                        "model_id": self.model_id,
                        "kind": "passage",
                    },
                    sort_keys=True,
                ).encode()
            ).hexdigest()
            keys[position] = key
            cached = (
                self.cache.get(key, model_id=self.model_id, dimension=384) if memory_cache else None
            )
            if cached is not None:
                documents[position] = cached
                total_chunks += cached.chunk_count
            else:
                plan = chunk_document(text, self._backend.tokenizer, self.config, kind="passage")
                missing.append(position)
                plans.append(plan)
                total_chunks += len(plan.inputs)
            if total_chunks > self.config.max_total_chunks:
                raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
        for position, document in zip(
            missing, self._encode_plans(tuple(plans), on_batch), strict=True
        ):
            documents[position] = document
            if memory_cache:
                self.cache.put(keys[position], document, model_id=self.model_id)
        return tuple(documents[position] for position in range(len(jobs)))
