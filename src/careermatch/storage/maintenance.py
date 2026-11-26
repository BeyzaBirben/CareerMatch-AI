import sqlite3
from collections import Counter
from datetime import timedelta

from careermatch.storage.database import SCHEMA, stamp
from careermatch.storage.freshness import assess
from careermatch.storage.repository import JobRepository, bounded


def statistics(repo: JobRepository) -> dict:
    now = repo.now()
    groups = dict.fromkeys(
        (
            "fresh_active",
            "closed",
            "stale",
            "unknown",
            "unchecked",
            "verification_failed",
            "retention_due",
        ),
        0,
    )
    cutoff = repo.retention_cutoff(now)
    providers = Counter()
    with repo.db.connection() as conn, conn:
        conn.execute("BEGIN")
        for row in conn.execute(
            "SELECT provider,status,checked,attempt_outcome,last_seen FROM jobs"
        ):
            providers[row["provider"]] += 1
            result = assess(
                row["status"],
                row["checked"],
                row["attempt_outcome"],
                now,
                repo.db.config.active_ttl_seconds,
            )
            if result.status == "closed":
                key = "closed"
            elif result.status == "unknown":
                key = "unknown"
            elif result.fresh_active:
                key = "fresh_active" if row["last_seen"] > cutoff else "retention_due"
            else:
                key = {
                    "never_checked": "unchecked",
                    "verification_failed": "verification_failed",
                    "invalid_timestamp": "verification_failed",
                }.get(result.verification, "stale")
            groups[key] += 1
        last = conn.execute(
            "SELECT outcome FROM sync_runs ORDER BY started DESC,owner LIMIT 1"
        ).fetchone()
        return {
            "schema": SCHEMA,
            "path": str(repo.db.path),
            "journal": conn.execute("PRAGMA journal_mode").fetchone()[0],
            "jobs": sum(providers.values()),
            "providers": dict(providers),
            "availability": groups,
            "cached_embeddings": conn.execute("SELECT count(*) FROM embeddings").fetchone()[0],
            "database_bytes": repo.db.path.stat().st_size,
            "latest_sync": last[0] if last else None,
            "sync_state": [
                dict(row)
                for row in conn.execute(
                    "SELECT provider,attempted,successful,next_allowed "
                    "FROM sync_state ORDER BY provider"
                )
            ],
        }


def prune(repo: JobRepository, conn: sqlite3.Connection, limit: int = 500) -> dict[str, int]:
    bounded(limit)
    now = repo.now()
    config = repo.db.config
    tables = ("jobs", "embeddings", "provenance", "status_history", "sync_runs")

    def counts() -> dict[str, int]:
        return {name: conn.execute(f"SELECT count(*) FROM {name}").fetchone()[0] for name in tables}

    before = counts()
    cutoff = repo.retention_cutoff(now)
    conn.execute(
        """DELETE FROM jobs WHERE id IN (SELECT id FROM jobs WHERE last_seen<=?
        ORDER BY last_seen,id LIMIT ?)""",
        (cutoff, limit),
    )
    repo.trim_jobs(conn, limit)
    for table, time_column, days in (
        ("status_history", "observed", config.history_days),
        ("sync_runs", "finished", config.sync_days),
    ):
        conn.execute(
            f"""DELETE FROM {table} WHERE rowid IN (SELECT rowid FROM {table}
            WHERE {time_column}<=? ORDER BY {time_column},rowid LIMIT ?)""",
            (stamp(now - timedelta(days=days)), limit),
        )
    conn.execute(
        """DELETE FROM embeddings WHERE rowid IN (
        SELECT e.rowid FROM embeddings e JOIN jobs j ON j.id=e.job
        WHERE e.input_hash IS NOT j.input_hash
        OR j.status='closed' ORDER BY e.rowid LIMIT ?)""",
        (limit,),
    )
    conn.execute(
        """DELETE FROM embeddings WHERE rowid IN (SELECT rowid FROM embeddings
        ORDER BY accessed,job,model LIMIT (SELECT min(?,max(0,count(*)-?)) FROM embeddings))""",
        (limit, config.max_embeddings),
    )
    after = counts()
    return {name: before[name] - after[name] for name in tables}


def cleanup(repo: JobRepository, *, dry_run: bool = True, limit: int = 500) -> dict[str, int]:
    with repo.db.transaction() as conn:
        removed = prune(repo, conn, limit)
        if dry_run:
            conn.rollback()
        return removed
