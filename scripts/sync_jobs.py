import argparse
import asyncio
import json
from dataclasses import asdict
from time import perf_counter

from careermatch.providers import JobDiscoveryService, ProviderRegistry, load_board_catalog
from careermatch.providers.jobicy.config import TURKEY_TECH, load_jobicy_config
from careermatch.storage.database import Database, load_config
from careermatch.storage.maintenance import statistics
from careermatch.storage.repository import JobRepository
from careermatch.storage.sync import SyncCoordinator


def main() -> int:
    cli = argparse.ArgumentParser(description="Synchronize the shared Jobicy pool.")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    cli.add_argument("--preset", choices=["turkey-tech"], default="turkey-tech")
    args = cli.parse_args()
    try:
        db = Database(load_config())
        repo = JobRepository(db)
        sync = SyncCoordinator(repo)
        config = load_jobicy_config()
        if not args.live:
            print(
                json.dumps(
                    {
                        "due": sync.due() if db.path.exists() else "requires_init",
                        "queries": [q.model_dump() for q in TURKEY_TECH],
                        "live": False,
                    }
                )
            )
            return 0
        service = JobDiscoveryService(ProviderRegistry(load_board_catalog()))
        start = perf_counter()
        report = asyncio.run(sync.run(service, config, live=True))
        elapsed = perf_counter() - start
        print(
            json.dumps(
                asdict(report) | {"wall_seconds": elapsed, "database": statistics(repo)}, indent=2
            )
        )
        return int(report.outcome not in ("complete", "empty", "deferred", "already_running"))
    except (OSError, ValueError) as exc:
        print(
            json.dumps(
                {
                    "error": type(exc).__name__,
                    "action": "Check database initialization and provider settings.",
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
