import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.validation import offline_inference
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.planning import SearchPreferences
from careermatch.providers.jobicy.eligibility import assess_geography
from careermatch.storage.database import Database, StorageConfig, StorageError, load_config
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.repository import JobRepository


def verify_model(config: StorageConfig) -> dict:
    from smoke_jobicy_matching import synthetic_candidate

    candidate = synthetic_candidate()
    preferences = SearchPreferences(
        selected_roles=["Backend Developer"], accepted_detected_skills=["Python", "FastAPI", "SQL"]
    )
    corpus, _, _ = load_evaluation_fixtures()
    baseline = TfidfBaseline().fit(corpus)
    with offline_inference():
        start = perf_counter()
        encoder = SemanticEncoder()
        report = {
            "source_mode": config.mode,
            "model_load_seconds": perf_counter() - start,
            "revision": encoder.config.model_revision,
        }
        if not encoder.real_model:
            raise StorageError("Local E5 weights required.")
        ranker = HybridRanker(baseline, encoder)
        previous = None
        for name in ("initial", "reopened"):
            start = perf_counter()
            repo = JobRepository(Database(config))
            jobs = tuple(
                s.listing.job
                for s in repo.list_jobs(10000, fresh_active=config.mode == "live")
                if s.listing.job.work_mode == "remote"
                and assess_geography(s.listing, "Türkiye").status == "compatible"
            )[:20]
            if not jobs:
                raise StorageError("No fresh geographically compatible stored jobs.")
            read = perf_counter() - start
            cache = SQLiteJobCache(repo)
            encoder.batch_cache = cache
            start = perf_counter()
            documents = encoder.encode_jobs(jobs)
            elapsed = perf_counter() - start
            report[name] = asdict(cache.metrics) | {
                "db_read_seconds": read,
                "vector_seconds": elapsed,
            }
            matrix = np.stack([d.vector for d in documents])
            if previous is not None and not np.array_equal(previous, matrix):
                raise StorageError("Reopened vectors differ.")
            previous = matrix
            if name == "initial":
                identities = tuple(job.identity for job in jobs)
            elif tuple(job.identity for job in jobs) != identities:
                raise StorageError("Stored job order changed during validation.")
        warm = ranker.build_index(jobs)
        before = ranker.rank(candidate, warm, top_k=len(jobs), preferences=preferences)
        encoder.batch_cache = None
        direct = ranker.build_index(jobs)
        after = ranker.rank(candidate, direct, top_k=len(jobs), preferences=preferences)
        equivalent = before == after and np.array_equal(
            warm.semantic.matrix, direct.semantic.matrix
        )
        report["uncached_vs_cached"] = {
            "identical_matches_and_vectors": equivalent,
            "compared": len(after),
            "max_vector_difference": float(
                np.max(np.abs(warm.semantic.matrix - direct.semantic.matrix))
            ),
        }
        if not equivalent or report["reopened"]["encoder_calls"]:
            raise StorageError("Cache equivalence check failed.")
        return report


def verify_synthetic() -> dict:
    from benchmark_storage import listing

    with TemporaryDirectory() as directory:
        config = StorageConfig(path=Path(directory) / "synthetic.sqlite3", mode="demo")
        repo = JobRepository(Database(config))
        repo.db.initialize()
        now = datetime.now(UTC)
        rows = [
            listing(i, now, text)
            for i, text in enumerate(
                (
                    "Build Python web services with SQL and FastAPI.",
                    "Maintain the fictional studio's Docker and Git infrastructure.",
                    "Use statistical analysis to explain product experiments.",
                    "Develop accessible interfaces using JavaScript.",
                ),
                1,
            )
        ]
        repo.upsert(rows)
        return verify_model(config)


def main() -> int:
    cli = argparse.ArgumentParser(description="Inspect stored job vectors offline.")
    cli.add_argument("--real-model", action="store_true")
    cli.add_argument(
        "--synthetic", action="store_true", help="Use an isolated temporary demo database."
    )
    args = cli.parse_args()
    if args.synthetic and not args.real_model:
        cli.error("--synthetic requires --real-model")
    try:
        config = load_config()
        if args.synthetic:
            report = verify_synthetic()
        elif args.real_model:
            report = verify_model(config)
        else:
            report = SQLiteJobCache(JobRepository(Database(config))).inspect()
        print(json.dumps(report, indent=2))
        return int(bool(report.get("invalid")))
    except (ValueError, OSError) as exc:
        print(
            json.dumps(
                {
                    "error": type(exc).__name__,
                    "action": "Check stored jobs, freshness, and local model files.",
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
