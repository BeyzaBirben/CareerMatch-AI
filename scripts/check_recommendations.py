import argparse
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from benchmark_storage import SyntheticBackend
from recommendation_demo import demo_discovery, resume

from careermatch.planning import SearchPreferences
from careermatch.schemas import SearchFilters
from careermatch.services import (
    CandidateService,
    ModelResources,
    RecommendationOptions,
    RecommendationService,
)
from careermatch.storage.database import Database, StorageConfig, StorageError, load_config
from careermatch.storage.repository import JobRepository


def equivalent(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, float):
        return math.isclose(left, right, abs_tol=1e-5, rel_tol=0)
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(equivalent(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(
            equivalent(a, b) for a, b in zip(left, right, strict=True)
        )
    return left == right


def run(args, directory):
    config = (
        StorageConfig(path=Path(directory) / "demo.sqlite3", mode="demo")
        if args.demo
        else load_config()
    )
    repo = JobRepository(Database(config))
    resources = ModelResources(
        repo, demo_backend=SyntheticBackend() if args.demo and not args.real_model else None
    )
    if args.demo:
        timestamp = datetime.now(UTC)
        discovery = demo_discovery(lambda: timestamp)
    else:
        discovery = None
    service = RecommendationService(repo, resources=resources, discovery=discovery)
    try:
        if args.demo or args.live_if_due:
            service.initialize_storage()
        content, filename = resume(args.language)
        start = perf_counter()
        analysis = CandidateService().analyze_resume(content, filename, args.language)
        preferences = SearchPreferences(
            selected_roles=("Backend Developer",),
            accepted_detected_skills=("Python", "FastAPI", "SQL"),
            filters=SearchFilters(country="Türkiye", remote_only=True, max_results=args.top_k),
        )
        local = RecommendationOptions(top_k=args.top_k, language=args.language, years_experience=2)
        first = service.recommend(
            analysis.profile,
            preferences,
            local.model_copy(
                update={"mode": "live_if_due" if args.demo or args.live_if_due else "local"}
            ),
        )
        full_seconds = perf_counter() - start
        repeat = service.recommend(analysis.profile, preferences, local)
        report = {
            "observed_at": datetime.now(UTC).isoformat(),
            "analysis": analysis.model_dump(),
            "first_end_to_end_seconds": full_seconds,
            "first": first.model_dump(mode="json"),
            "repeat": repeat.model_dump(mode="json", exclude={"recommendations"}),
            "repeat_equivalent": bool(first.recommendations)
            and equivalent(
                [i.model_dump(mode="json") for i in first.recommendations],
                [i.model_dump(mode="json") for i in repeat.recommendations],
            ),
        }
        if args.verify_equivalence and repeat.recommendations:
            lookup = resources.cache.lookup

            def force_misses(*args, **kwargs):
                _, expected, invalid = lookup(*args, **kwargs)
                return {}, expected, invalid

            with (
                patch.object(resources.cache, "lookup", force_misses),
                patch.object(resources.cache, "_save", return_value=0),
            ):
                recomputed = service.recommend(analysis.profile, preferences, local)
            report["uncached"] = recomputed.model_dump(mode="json", exclude={"recommendations"})
            report["uncached_equivalent"] = (
                repeat.model_ids == recomputed.model_ids
                and repeat.pool == recomputed.pool
                and equivalent(
                    [i.model_dump(mode="json") for i in repeat.recommendations],
                    [i.model_dump(mode="json") for i in recomputed.recommendations],
                )
            )
        return report
    finally:
        service.close()


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    for flag in ("demo", "local", "live-if-due"):
        mode.add_argument("--" + flag, action="store_true")
    parser.add_argument("--real-model", action="store_true")
    parser.add_argument("--verify-equivalence", action="store_true")
    parser.add_argument("--preset", choices=["turkey-tech"], default="turkey-tech")
    parser.add_argument("--language", choices=["tr", "en"], default="en")
    parser.add_argument("--top-k", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.top_k <= 50 or (args.real_model and not args.demo):
        parser.error("Use Top-K 1–50 and --real-model only with --demo.")
    try:
        with TemporaryDirectory() as directory:
            report = run(args, directory)
    except (StorageError, OSError):
        print(json.dumps({"status": "storage_unavailable", "action": "Check local storage setup."}))
        return 1
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return int(not report["repeat_equivalent"] or report.get("uncached_equivalent") is False)


if __name__ == "__main__":
    raise SystemExit(main())
