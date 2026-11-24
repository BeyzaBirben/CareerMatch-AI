from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.metrics.pairwise import cosine_similarity

from careermatch.matching.corpus import validated_texts
from careermatch.matching.exceptions import MatchingError, MatchingErrorCode
from careermatch.matching.models import BaselineMatch, LexicalContribution, MatchWarning
from careermatch.matching.preprocessing import TechnicalTokenizer
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.schemas import CandidateProfile, CanonicalJob, DescriptionQuality
from careermatch.skills import load_taxonomy


@dataclass(frozen=True, repr=False)
class JobIndex:
    model_id: str
    jobs: tuple[CanonicalJob, ...]
    matrix: csr_matrix

    def __repr__(self) -> str:
        return f"JobIndex(jobs={len(self.jobs)})"


def build_job_index(baseline: TfidfBaseline, jobs: Sequence[CanonicalJob]) -> JobIndex:
    if not isinstance(jobs, (tuple, list)):
        raise MatchingError(MatchingErrorCode.INVALID_INPUT)
    if len(jobs) > baseline.limits.max_jobs:
        raise MatchingError(MatchingErrorCode.RESOURCE_LIMIT)
    try:
        validated = tuple(CanonicalJob.model_validate(job) for job in jobs)
    except (ValueError, TypeError):
        raise MatchingError(MatchingErrorCode.INVALID_INPUT) from None
    identities = [job.identity for job in validated]
    if len(identities) != len(set(identities)):
        raise MatchingError(MatchingErrorCode.DUPLICATE_JOBS)
    texts = tuple(" ".join((job.title, job.description)).strip() for job in validated)
    validated_texts(texts, baseline.limits, baseline.limits.max_jobs)
    matrix = baseline.transform(texts)
    for array in (matrix.data, matrix.indices, matrix.indptr):
        array.flags.writeable = False
    return JobIndex(baseline.metadata.model_id, validated, matrix)


def _candidate_text(candidate: CandidateProfile | str) -> str:
    if isinstance(candidate, str):
        return candidate
    try:
        return CandidateProfile.model_validate(candidate).clean_text
    except (ValueError, TypeError):
        raise MatchingError(MatchingErrorCode.INVALID_INPUT) from None


def _explanation_allowlist(casing: str) -> set[str]:
    tokenizer = TechnicalTokenizer(casing)
    return {" ".join(tokenizer(skill.name)) for skill in load_taxonomy().skills}


def rank_job_index(
    baseline: TfidfBaseline,
    candidate: CandidateProfile | str,
    index: JobIndex,
    *,
    top_k: int = 10,
) -> tuple[BaselineMatch, ...]:
    if type(top_k) is not int or not 1 <= top_k <= baseline.limits.max_jobs:
        raise MatchingError(MatchingErrorCode.INVALID_INPUT)
    if not isinstance(index, JobIndex) or index.model_id != baseline.metadata.model_id:
        raise MatchingError(MatchingErrorCode.INVALID_STATE)
    if (
        len(index.jobs) > baseline.limits.max_jobs
        or not isinstance(index.matrix, csr_matrix)
        or index.matrix.shape != (len(index.jobs), baseline.metadata.vocabulary_size)
        or not np.isfinite(index.matrix.data).all()
        or np.any(index.matrix.data < 0)
    ):
        raise MatchingError(MatchingErrorCode.INVALID_STATE)
    candidate_vector = baseline.transform((_candidate_text(candidate),))
    if not index.jobs:
        return ()
    scores_matrix = cosine_similarity(candidate_vector, index.matrix, dense_output=False)
    scores = np.zeros(len(index.jobs), dtype=np.float64)
    scores[scores_matrix.indices] = scores_matrix.data
    if not np.isfinite(scores).all() or np.any(scores < -1e-10) or np.any(scores > 1 + 1e-10):
        raise MatchingError(MatchingErrorCode.INVALID_STATE)
    scores = np.clip(scores, 0.0, 1.0)
    order = sorted(
        range(len(index.jobs)), key=lambda row: (-float(scores[row]), index.jobs[row].identity)
    )
    vocabulary = tuple(baseline.vocabulary)
    feature_names = sorted(vocabulary, key=baseline.vocabulary.get)
    allowed = _explanation_allowlist(baseline.config.casing)
    results = []
    for rank, row in enumerate(order[:top_k], 1):
        job = index.jobs[row]
        warnings = []
        if candidate_vector.nnz == 0:
            warnings.append(MatchWarning.CANDIDATE_ZERO_VECTOR)
        if index.matrix.getrow(row).nnz == 0:
            warnings.append(MatchWarning.JOB_ZERO_VECTOR)
        if job.description_quality == DescriptionQuality.MISSING:
            warnings.append(MatchWarning.TITLE_ONLY)
        elif job.description_quality == DescriptionQuality.SNIPPET:
            warnings.append(MatchWarning.SNIPPET)
        overlap = candidate_vector.multiply(index.matrix.getrow(row)).tocsr()
        terms = [
            LexicalContribution(term=feature_names[column], contribution=float(value))
            for column, value in zip(overlap.indices, overlap.data, strict=True)
            if value > 0 and feature_names[column] in allowed
        ]
        terms.sort(key=lambda term: (-term.contribution, term.term))
        results.append(
            BaselineMatch(
                job=job,
                rank=rank,
                cosine_similarity=float(scores[row]),
                model_id=index.model_id,
                lexical_overlap=tuple(terms[: baseline.limits.max_explanation_terms]),
                warnings=tuple(warnings),
                reason_codes=(
                    "TFIDF_BASELINE_ONLY",
                    *(("NO_SHARED_LEXICAL_FEATURES",) if scores[row] == 0 else ()),
                ),
            )
        )
    return tuple(results)


def rank_jobs(
    baseline: TfidfBaseline,
    candidate: CandidateProfile | str,
    jobs: Sequence[CanonicalJob],
    *,
    top_k: int = 10,
) -> tuple[BaselineMatch, ...]:
    return rank_job_index(baseline, candidate, build_job_index(baseline, jobs), top_k=top_k)
