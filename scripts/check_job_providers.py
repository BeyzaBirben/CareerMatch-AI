import argparse
import asyncio
import json
from collections import Counter
from pathlib import Path

from careermatch.providers import (
    FetchLimits,
    JobDiscoveryService,
    ProviderRegistry,
    load_board_catalog,
)
from careermatch.providers.config import DEFAULT_CATALOG
from careermatch.providers.http import board_gate


async def run(args: argparse.Namespace) -> int:
    catalog = load_board_catalog(args.catalog)
    if args.live and args.board is None:
        raise ValueError("Live validation requires a catalog board identifier.")
    boards = (catalog.select(args.board),) if args.board else catalog.boards
    boards = tuple(board for board in boards if args.provider in (None, board.provider))
    if args.board and not boards:
        raise ValueError("Selected board does not belong to this provider.")
    if not args.live:
        print(
            json.dumps(
                [
                    {
                        "provider": b.provider,
                        "board": b.id,
                        "slug": b.slug,
                        "company": b.company,
                        "verification": b.verification,
                        "enabled": b.enabled,
                        "retrieval_permission": b.retrieval_permission,
                        "processing_permission": b.processing_permission,
                        "gate": board_gate(b),
                        "source": str(b.careers_url),
                        "mode": "catalog_only",
                    }
                    for b in boards
                ],
                ensure_ascii=True,
                indent=2,
            )
        )
        return 0
    service = JobDiscoveryService(
        ProviderRegistry(catalog),
        limits=FetchLimits(
            max_boards=1,
            max_pages=2,
            max_attempts=4,
            max_board_records=100,
            deadline_seconds=15,
        ),
    )
    result = await service.fetch_boards([b.id for b in boards], live=True)
    item = result.boards[0]
    board = item.board
    report = {
        "provider": board.provider,
        "board": board.id,
        "slug": board.slug,
        "company": board.company,
        "verification": board.verification,
        "source": str(board.careers_url),
        "retrieval_permission": board.retrieval_permission,
        "processing_permission": board.processing_permission,
        "status": item.outcome.value,
        "complete": item.complete,
        "retrieved_at": item.retrieved_at.isoformat() if item.retrieved_at else None,
        "stats": item.stats.model_dump(mode="json"),
        "description_quality": dict(Counter(j.description_quality for j in item.jobs)),
        "known_work_mode": sum(j.work_mode != "unknown" for j in item.jobs),
        "known_employment_type": sum(j.employment_type != "unknown" for j in item.jobs),
        "known_publication_date": sum(j.posted_at is not None for j in item.jobs),
        "warnings": item.warnings,
    }
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if item.complete else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check a public ATS board catalog or perform a bounded live check."
    )
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--board")
    parser.add_argument("--provider", choices=("lever", "greenhouse"))
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        return asyncio.run(run(args))
    except ValueError as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
