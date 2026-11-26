import argparse
import json

from careermatch.storage.database import Database, StorageError, load_config
from careermatch.storage.maintenance import cleanup, statistics
from careermatch.storage.repository import JobRepository


def main() -> int:
    cli = argparse.ArgumentParser(description="Inspect local job storage offline.")
    action = cli.add_mutually_exclusive_group(required=True)
    for name in ("init", "stats", "integrity-check", "freshness", "cleanup"):
        action.add_argument("--" + name, action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    if args.dry_run and not args.cleanup:
        cli.error("--dry-run requires --cleanup")
    try:
        db = Database(load_config())
        if args.init:
            db.initialize()
        repo = JobRepository(db)
        report = statistics(repo)
        if args.cleanup:
            report["removed"] = cleanup(repo, dry_run=args.dry_run)
            report["dry_run"] = args.dry_run
        if args.integrity_check or args.init:
            report["integrity_ok"] = db.integrity()
        print(json.dumps(report, indent=2))
        return int(report.get("integrity_ok") is False)
    except (StorageError, ValueError, OSError) as exc:
        print(
            json.dumps(
                {
                    "error": type(exc).__name__,
                    "action": "Check configuration and run --init on a local database.",
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
