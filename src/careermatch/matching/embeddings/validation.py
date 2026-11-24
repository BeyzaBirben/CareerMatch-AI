import argparse
import ctypes
import json
import math
import platform
import socket
import statistics
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np

from careermatch.matching.embeddings.encoder import SemanticEncoder
from careermatch.matching.embeddings.evaluation import REPORT_ROOT, write_report
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.matching.embeddings.ranking import (
    build_semantic_job_index,
    rank_semantic_job_index,
    rank_semantic_jobs,
)
from careermatch.schemas import CanonicalJob


@contextmanager
def offline_inference() -> Iterator[None]:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise EmbeddingError(EmbeddingErrorCode.MODEL_UNAVAILABLE)

    with (
        patch.object(socket, "create_connection", forbidden),
        patch.object(socket.socket, "connect", forbidden),
    ):
        yield


def smoke_test(encoder: SemanticEncoder) -> dict:
    if not encoder.real_model:
        raise EmbeddingError(EmbeddingErrorCode.MODEL_UNAVAILABLE)
    english = "Python FastAPI PostgreSQL backend software services"
    turkish = "Python ve FastAPI ile backend servisleri geliştirdim. PostgreSQL kullandım."
    first = encoder.encode_candidate(english)
    repeated = encoder.encode_candidate(english)
    translated = encoder.encode_candidate(turkish)
    long = encoder.encode_candidate("Technical Skills Python FastAPI PostgreSQL Docker.\n" * 150)
    if (
        first.vector.shape != (384,)
        or not np.isfinite(first.vector).all()
        or not np.isclose(np.linalg.norm(first.vector), 1.0, atol=1e-5)
        or not np.allclose(first.vector, repeated.vector, atol=1e-5, rtol=1e-5)
        or long.chunk_count <= 1
        or translated.chunk_count < 1
    ):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR)
    jobs = [
        CanonicalJob(
            source="demo",
            external_id="related",
            title="Python Backend Developer",
            description="Build FastAPI software services using Python and PostgreSQL.",
            description_quality="full",
            source_state="demo",
            fetched_at=datetime(2026, 11, 24, tzinfo=UTC),
        ),
        CanonicalJob(
            source="demo",
            external_id="unrelated",
            title="Ceramic Artist",
            description="Create pottery and ceramic sculptures.",
            description_quality="full",
            source_state="demo",
            fetched_at=datetime(2026, 11, 24, tzinfo=UTC),
        ),
    ]
    results = rank_semantic_jobs(encoder, english, jobs, top_k=2)
    if results[0].job.external_id != "related":
        raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR)
    return {
        "real_model_verified": True,
        "network_disabled": True,
        "dimension": 384,
        "finite_normalized": True,
        "repeat_tolerance": 1e-5,
        "repeat_max_absolute_difference": float(np.max(np.abs(first.vector - repeated.vector))),
        "long_document_chunks": long.chunk_count,
        "languages_encoded": ["en", "tr"],
        "ranking": [
            {"job_id": result.job.external_id, "raw_cosine": result.raw_cosine_similarity}
            for result in results
        ],
    }


def _peak_working_set() -> int | None:
    if platform.system() != "Windows":
        return None
    try:
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                *(
                    (name, ctypes.c_size_t)
                    for name in (
                        "PeakWorkingSetSize",
                        "WorkingSetSize",
                        "QuotaPeakPagedPoolUsage",
                        "QuotaPagedPoolUsage",
                        "QuotaPeakNonPagedPoolUsage",
                        "QuotaNonPagedPoolUsage",
                        "PagefileUsage",
                        "PeakPagefileUsage",
                    )
                ),
            ]

        current = ctypes.windll.kernel32.GetCurrentProcess
        current.restype = wintypes.HANDLE
        function = ctypes.windll.psapi.GetProcessMemoryInfo
        function.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        function.restype = wintypes.BOOL
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if function(current(), ctypes.byref(counters), counters.cb):
            return int(counters.PeakWorkingSetSize)
    except (AttributeError, OSError):
        return None
    return None


def benchmark(encoder: SemanticEncoder, *, jobs_count: int = 100, repeats: int = 5) -> dict:
    if (
        type(jobs_count) is not int
        or not 1 <= jobs_count <= encoder.config.max_jobs
        or type(repeats) is not int
        or not 1 <= repeats <= 25
    ):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_CONFIG)
    templates = (
        ("Backend Engineer", "Python FastAPI PostgreSQL Docker REST API backend services"),
        ("Frontend Engineer", "React TypeScript JavaScript HTML CSS web interfaces"),
        ("Data Analyst", "Python Pandas SQL NumPy statistics reporting"),
        ("Cloud Engineer", "AWS Terraform Docker Kubernetes Linux infrastructure deployment"),
    )
    jobs = [
        CanonicalJob(
            source="demo",
            external_id=f"benchmark-{number:04d}",
            title=templates[number % 4][0],
            description=templates[number % 4][1],
            description_quality="full",
            source_state="demo",
            fetched_at=datetime(2026, 11, 24, tzinfo=UTC),
        )
        for number in range(jobs_count)
    ]
    query = "Python FastAPI PostgreSQL Docker backend services"
    start = time.perf_counter()
    candidate = encoder.encode_candidate(query)
    candidate_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    documents = encoder.encode_jobs(jobs)
    jobs_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    index = build_semantic_job_index(encoder, jobs)
    index_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    rank_semantic_job_index(encoder, query, index, top_k=min(10, encoder.config.max_jobs))
    first_ms = (time.perf_counter() - start) * 1000
    for _ in range(2):
        rank_semantic_job_index(encoder, query, index, top_k=min(10, encoder.config.max_jobs))
    timings = []
    for _ in range(repeats):
        start = time.perf_counter()
        rank_semantic_job_index(encoder, query, index, top_k=min(10, encoder.config.max_jobs))
        timings.append((time.perf_counter() - start) * 1000)
    return {
        "python": platform.python_version(),
        "system": platform.system(),
        "processor": platform.processor(),
        "dependencies": encoder.runtime_versions,
        "model_revision": encoder.config.model_revision,
        "device": encoder.config.device,
        "batch_size": encoder.config.batch_size,
        "embedding_dimension": 384,
        "jobs": jobs_count,
        "job_chunks": sum(item.chunk_count for item in documents),
        "candidate_chunks": candidate.chunk_count,
        "warmup": 2,
        "measured_runs": repeats,
        "candidate_embedding_ms": round(candidate_ms, 3),
        "job_embedding_ms": round(jobs_ms, 3),
        "index_assembly_after_job_cache_ms": round(index_ms, 3),
        "first_ranking_ms": round(first_ms, 3),
        "prepared_index_query_median_ms": round(statistics.median(timings), 3),
        "prepared_index_query_p95_ms": round(sorted(timings)[math.ceil(0.95 * repeats) - 1], 3),
        "cache": encoder.cache.statistics(),
        "process_peak_working_set_bytes": _peak_working_set(),
        "limitation": "local_synthetic_templates_not_hardware_independent_or_quality_evidence",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explicit real local E5 smoke test and CPU benchmark."
    )
    parser.add_argument("--benchmark-jobs", type=int, default=100)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", type=Path, default=REPORT_ROOT / "smoke.json")
    arguments = parser.parse_args(argv)
    try:
        with offline_inference():
            start = time.perf_counter()
            encoder = SemanticEncoder()
            loading_ms = (time.perf_counter() - start) * 1000
            report = {
                "model_id": encoder.model_id,
                "model_revision": encoder.config.model_revision,
                "model_loading_ms": round(loading_ms, 3),
                "smoke": smoke_test(encoder),
                "benchmark": benchmark(
                    encoder, jobs_count=arguments.benchmark_jobs, repeats=arguments.repeats
                ),
            }
        write_report(report, arguments.output)
    except EmbeddingError as error:
        parser.exit(2, str(error) + "\n")
    print(json.dumps(report, sort_keys=True))
    return 0
