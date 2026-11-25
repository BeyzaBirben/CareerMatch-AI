import argparse
import asyncio
import json
from collections import Counter
from pathlib import Path

from careermatch.providers import JobDiscoveryService, ProviderRegistry, load_board_catalog
from careermatch.providers.jobicy.config import (
    DEFAULT_CONFIG,
    TURKEY_TECH,
    FeedQuery,
    JobicyConfig,
    JobicyLimits,
    TaxonomyRequest,
    load_jobicy_config,
)
from careermatch.providers.jobicy.models import FeedDiscovery
from careermatch.providers.models import ProviderFailure
from careermatch.schemas import SearchFilters


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="Validate Jobicy settings or query the public API."
    )
    result.add_argument("--live", action="store_true")
    result.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    selection = result.add_mutually_exclusive_group()
    selection.add_argument("--geo")
    selection.add_argument("--preset", choices=("turkey-tech",))
    selection.add_argument("--taxonomy", choices=("locations", "industries", "both"))
    result.add_argument("--industry", default="engineering")
    result.add_argument("--count", type=int)
    result.add_argument("--max-pages", type=int)
    result.add_argument("--check-count", type=int, default=20)
    return result


def settings(args: argparse.Namespace) -> tuple[JobicyConfig, tuple[FeedQuery, ...]]:
    config = load_jobicy_config(args.config)
    limits = config.limits.model_dump()
    if args.max_pages is not None:
        limits["max_pages"] = args.max_pages
    config = JobicyConfig.model_validate(config.model_dump() | {"limits": JobicyLimits(**limits)})
    count = config.limits.page_size if args.count is None else args.count
    geos = (args.geo,) if args.geo else tuple(query.geo for query in TURKEY_TECH)
    queries = tuple(FeedQuery(geo=geo, industry=args.industry, count=count) for geo in geos)
    if len(queries) > config.max_queries or count > config.limits.page_size:
        raise ValueError("Jobicy query budget exceeded.")
    if not 0 <= args.check_count <= 100:
        raise ValueError("Invalid status-check limit.")
    return config, queries


def summarize(result: FeedDiscovery) -> dict:
    jobs = result.listings
    status = (
        Counter(entry.status for entry in result.availability.entries)
        if result.availability
        else Counter()
    )
    return {
        "provider": "Jobicy",
        "queries": [
            row.model_dump(mode="json") | {"complete": row.complete} for row in result.queries
        ],
        "raw_records": sum(row.stats.raw_records for row in result.queries),
        "normalized_records": sum(row.stats.normalized for row in result.queries),
        "invalid_records": sum(row.stats.invalid for row in result.queries),
        "duplicates": result.duplicates,
        "unique_records": len(jobs),
        "geography_labels": dict(Counter(row.metadata.geography or "unknown" for row in jobs)),
        "geography_assessments": dict(Counter(item.status for item in result.geography.values())),
        "filter_counts": result.filter_counts,
        "eligible_records": len(result.eligible),
        "quality": dict(Counter(row.job.description_quality for row in jobs)),
        "known_publication": sum(row.job.posted_at is not None for row in jobs),
        "known_salary_amount": sum(
            bool(
                row.metadata.salary
                and (
                    row.metadata.salary.minimum is not None
                    or row.metadata.salary.maximum is not None
                )
            )
            for row in jobs
        ),
        "known_employment": sum(bool(row.metadata.employment_types) for row in jobs),
        "status": dict.fromkeys(("active", "closed", "unknown"), 0)
        | dict(status)
        | {
            "unchecked": len(jobs) - sum(status.values()),
            "outcome": result.availability.outcome if result.availability else None,
            "attempts": result.availability.attempts if result.availability else 0,
            "elapsed_seconds": result.availability.elapsed_seconds if result.availability else None,
            "checked_at": sorted(
                {
                    entry.checked_at.isoformat()
                    for entry in result.availability.entries
                    if entry.checked_at
                }
            )
            if result.availability
            else [],
        },
        "http_attempts": result.attempts,
        "paced_seconds": result.paced_seconds,
        "feed_seconds": sum(row.stats.elapsed_seconds for row in result.queries),
        "normalization_seconds": result.normalization_seconds,
        "dedup_seconds": result.dedup_seconds,
        "filter_seconds": result.filter_seconds,
        "discovery_seconds": result.elapsed_seconds,
    }


async def check(args: argparse.Namespace) -> int:
    config, queries = settings(args)
    if not args.live:
        print(
            json.dumps(
                {
                    "mode": "offline",
                    "config": config.model_dump(mode="json"),
                    "queries": [query.model_dump() for query in queries],
                },
                indent=2,
            )
        )
        return 0
    service = JobDiscoveryService(ProviderRegistry(load_board_catalog()))
    if args.taxonomy:
        kinds = ("locations", "industries") if args.taxonomy == "both" else (args.taxonomy,)
        result = {}
        for kind in kinds:
            try:
                result[kind] = await service.jobicy_taxonomy(
                    TaxonomyRequest(kind=kind), config, live=True
                )
            except ProviderFailure as error:
                result[kind] = {"outcome": error.outcome.value}
        print(json.dumps(result, indent=2))
        return int(any(isinstance(value, dict) for value in result.values()))
    report = await service.fetch_jobicy(
        queries,
        config,
        filters=SearchFilters(country="Türkiye", remote_only=True, max_results=100),
        check_count=args.check_count,
        live=True,
    )
    print(json.dumps(summarize(report), indent=2))
    return 0 if any(row.complete or row.stats.normalized for row in report.queries) else 1


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    try:
        return asyncio.run(check(args))
    except ValueError:
        cli.exit(2, "Invalid Jobicy arguments or configuration.\n")


if __name__ == "__main__":
    raise SystemExit(main())
