from collections.abc import Sequence
from dataclasses import dataclass, field
from time import perf_counter

import numpy as np

from careermatch.matching.embeddings.encoder import SemanticEncoder, validate_jobs
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.matching.embeddings.models import SemanticMatch, SemanticWarning
from careermatch.schemas import CandidateProfile, CanonicalJob, DescriptionQuality


@dataclass(frozen=True)
class SemanticJobIndex:
    jobs: tuple[CanonicalJob, ...] = field(repr=False)
    matrix: np.ndarray = field(repr=False)
    model_id: str
    model_revision: str
    representation_fingerprint: str
    chunk_counts: tuple[int, ...]


def build_semantic_job_index(
    encoder: SemanticEncoder,
    jobs: Sequence[CanonicalJob],
) -> SemanticJobIndex:
    jobs = validate_jobs(jobs, encoder.config)
    documents = encoder.encode_jobs(jobs)
    matrix = (
        np.stack([document.vector for document in documents])
        if documents
        else (np.empty((0, 384), dtype=np.float32))
    )
    matrix.flags.writeable = False
    return SemanticJobIndex(
        jobs,
        matrix,
        encoder.model_id,
        encoder.config.model_revision,
        encoder.config.fingerprint,
        tuple(document.chunk_count for document in documents),
    )


def semantic_cosine_scores(candidate: np.ndarray, jobs: np.ndarray) -> np.ndarray:
    try:
        candidate, jobs = np.asarray(candidate), np.asarray(jobs)
        if (
            candidate.shape != (384,)
            or jobs.ndim != 2
            or jobs.shape[1] != 384
            or not np.isfinite(candidate).all()
            or not np.isfinite(jobs).all()
            or not np.isclose(np.linalg.norm(candidate), 1.0, atol=1e-5)
            or not np.allclose(np.linalg.norm(jobs, axis=1), 1.0, atol=1e-5)
        ):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR)
        scores = jobs.astype(np.float64) @ candidate.astype(np.float64)
        if not np.isfinite(scores).all() or np.any(np.abs(scores) > 1 + 1e-5):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR)
        return np.clip(scores, -1.0, 1.0)
    except EmbeddingError:
        raise
    except (ValueError, TypeError):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR) from None


def rank_semantic_job_index(
    encoder: SemanticEncoder,
    candidate: CandidateProfile | str,
    index: SemanticJobIndex,
    *,
    top_k: int = 10,
    timings: dict | None = None,
) -> tuple[SemanticMatch, ...]:
    if type(top_k) is not int or not 1 <= top_k <= encoder.config.max_jobs:
        raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT)
    if (
        not isinstance(index, SemanticJobIndex)
        or index.model_id != encoder.model_id
        or index.model_revision != encoder.config.model_revision
        or index.representation_fingerprint != encoder.config.fingerprint
        or not isinstance(index.matrix, np.ndarray)
        or index.matrix.shape != (len(index.jobs), 384)
        or len(index.chunk_counts) != len(index.jobs)
        or len(index.jobs) > encoder.config.max_jobs
        or any(
            type(count) is not int or not 1 <= count <= encoder.config.max_chunks_per_document
            for count in index.chunk_counts
        )
        or sum(index.chunk_counts) > encoder.config.max_total_chunks
    ):
        raise EmbeddingError(EmbeddingErrorCode.INCOMPATIBLE_INDEX)
    if not index.jobs:
        return ()
    start = perf_counter()
    try:
        document = encoder.encode_candidate(candidate)
    finally:
        if timings is not None:
            timings["candidate_encoding"] = perf_counter() - start
    scores = semantic_cosine_scores(document.vector, index.matrix)
    order = sorted(
        range(len(index.jobs)), key=lambda row: (-float(scores[row]), index.jobs[row].identity)
    )
    results = []
    for rank, position in enumerate(order[:top_k], 1):
        job = index.jobs[position]
        warnings = []
        if job.description_quality == DescriptionQuality.MISSING:
            warnings.append(SemanticWarning.TITLE_ONLY)
        elif job.description_quality == DescriptionQuality.SNIPPET:
            warnings.append(SemanticWarning.SNIPPET)
        if document.chunk_count > 1 or index.chunk_counts[position] > 1:
            warnings.append(SemanticWarning.LONG_DOCUMENT)
        raw = float(scores[position])
        results.append(
            SemanticMatch(
                job=job,
                rank=rank,
                raw_cosine_similarity=raw,
                normalized_semantic_score=(raw + 1) / 2,
                model_id=encoder.model_id,
                model_revision=encoder.config.model_revision,
                warnings=tuple(warnings),
            )
        )
    return tuple(results)


def rank_semantic_jobs(
    encoder: SemanticEncoder,
    candidate: CandidateProfile | str,
    jobs: Sequence[CanonicalJob],
    *,
    top_k: int = 10,
) -> tuple[SemanticMatch, ...]:
    return rank_semantic_job_index(
        encoder, candidate, build_semantic_job_index(encoder, jobs), top_k=top_k
    )
