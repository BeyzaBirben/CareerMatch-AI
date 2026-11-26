import sqlite3
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import uuid4

from careermatch.providers.jobicy.config import TURKEY_TECH, FeedQuery, JobicyConfig
from careermatch.providers.jobicy.models import FeedListing, StatusEntry
from careermatch.providers.service import JobDiscoveryService
from careermatch.storage.database import StorageError, canonical_json, stamp
from careermatch.storage.maintenance import prune
from careermatch.storage.repository import JobRepository, bounded


@dataclass
class SyncReport:
    outcome: str
    scope: tuple[str, ...] = ()
    pages: int = 0
    attempts: int = 0
    raw: int = 0
    normalized: int = 0
    invalid: int = 0
    duplicates: int = 0
    writes: dict[str, int] = field(default_factory=dict)
    status: dict[str, int] = field(default_factory=dict)
    removed: dict[str, int] = field(default_factory=dict)
    errors: tuple[str, ...] = ()
    seconds: float = 0


class LeaseLost(StorageError):
    pass


class SyncCoordinator:
    def __init__(self, repo: JobRepository):
        self.repo = repo

    def _state(self, conn: sqlite3.Connection) -> str:
        if not all(
            self.repo.allowed(conn, "jobicy", action)
            for action in ("retrieve", "process", "persist")
        ):
            return "permission_denied"
        row = conn.execute("SELECT * FROM sync_state WHERE provider='jobicy'").fetchone()
        now = stamp(self.repo.now())
        if row and row["owner"] and row["expires"] > now:
            return "already_running"
        if row and row["next_allowed"] > now:
            return "deferred"
        return "due"

    def due(self) -> str:
        with self.repo.db.connection() as conn:
            return self._state(conn)

    def acquire(self, scope: tuple[FeedQuery, ...]) -> tuple[str, str | None]:
        with self.repo.db.transaction() as conn:
            state = self._state(conn)
            if state != "due":
                return state, None
            owner = uuid4().hex
            now = self.repo.now()
            conn.execute(
                """UPDATE sync_runs SET outcome='interrupted',finished=? WHERE owner=
                (SELECT owner FROM sync_state WHERE provider='jobicy') AND finished IS NULL""",
                (stamp(now),),
            )
            conn.execute(
                """INSERT INTO sync_state(provider,owner,expires,attempted,next_allowed)
                VALUES('jobicy',?,?,?,?) ON CONFLICT(provider) DO UPDATE SET owner=excluded.owner,
                expires=excluded.expires,attempted=excluded.attempted,next_allowed=excluded.next_allowed""",
                (
                    owner,
                    stamp(now + timedelta(minutes=5)),
                    stamp(now),
                    stamp(now + timedelta(seconds=self.repo.db.config.minimum_seconds)),
                ),
            )
            conn.execute(
                """INSERT INTO sync_runs(owner,provider,started,outcome,scope)
                VALUES(?,'jobicy',?,'running',?)""",
                (owner, stamp(now), canonical_json([q.model_dump() for q in scope])),
            )
            return "acquired", owner

    def fence(self, conn: sqlite3.Connection, owner: str) -> None:
        if not conn.execute(
            """SELECT 1 FROM sync_state WHERE provider='jobicy'
            AND owner=? AND expires>?""",
            (owner, stamp(self.repo.now())),
        ).fetchone():
            raise LeaseLost("Synchronization lease expired or replaced.")

    def finish(
        self,
        conn: sqlite3.Connection,
        owner: str,
        report: SyncReport,
        *,
        provider_delay: float = 0.0,
    ) -> None:
        self.fence(conn, owner)
        now = self.repo.now()
        success = report.outcome in ("complete", "empty")
        delay = max(provider_delay, self.repo.db.config.target_seconds if success else 0)
        try:
            next_allowed = now + timedelta(seconds=delay)
        except OverflowError:
            next_allowed = datetime.max.replace(tzinfo=UTC)
        conn.execute(
            """UPDATE sync_state SET owner=NULL,expires=NULL,
            successful=CASE WHEN ? THEN ? ELSE successful END,
            next_allowed=max(next_allowed,?)
            WHERE owner=?""",
            (
                success,
                stamp(now),
                stamp(next_allowed),
                owner,
            ),
        )
        conn.execute(
            "UPDATE sync_runs SET finished=?,outcome=?,summary=? WHERE owner=?",
            (stamp(now), report.outcome, canonical_json(asdict(report)), owner),
        )

    async def run(
        self,
        discovery: JobDiscoveryService,
        config: JobicyConfig,
        *,
        queries: tuple[FeedQuery, ...] = TURKEY_TECH,
        check_count: int | None = None,
        live: bool = False,
    ) -> SyncReport:
        maximum = self.repo.db.config.status_id_limit
        selection_limit = maximum if check_count is None else bounded(check_count, maximum)
        config = JobicyConfig.model_validate(config)
        scope = tuple(dict.fromkeys(FeedQuery.model_validate(q) for q in queries))
        if not 1 <= len(scope) <= config.max_queries:
            raise StorageError("Invalid synchronization scope.")
        if not config.enabled or live != (self.repo.db.config.mode == "live"):
            return SyncReport("permission_denied")
        discovery._verify_mode(live)
        state, owner = self.acquire(scope)
        report = SyncReport(state, tuple(f"{q.geo}/{q.industry}/{q.count}" for q in scope))
        if not owner:
            return report
        started = perf_counter()

        def store_feed(
            rows: tuple[FeedListing, ...], observations: tuple[FeedListing, ...]
        ) -> tuple[int, ...]:
            with self.repo.db.transaction() as conn:
                self.fence(conn, owner)
                report.writes = dict(self.repo.store_discovery(conn, rows, observations))
                conn.execute(
                    "UPDATE sync_runs SET summary=? WHERE owner=?",
                    (canonical_json({"writes": report.writes}), owner),
                )
                return self.repo.status_due(conn, selection_limit)

        try:
            feed = await discovery.fetch_jobicy(
                scope, config, status_selection=store_feed, live=live
            )
            report.pages = sum(q.stats.pages for q in feed.queries)
            report.attempts = feed.attempts
            report.raw = sum(q.stats.raw_records for q in feed.queries)
            report.normalized = sum(q.stats.normalized for q in feed.queries)
            report.invalid = sum(q.stats.invalid for q in feed.queries)
            report.duplicates = feed.duplicates
            errors = [q.outcome.value for q in feed.queries if not q.complete]
            availability = feed.availability
            entries = list(availability.entries) if availability else []
            if availability:
                observed = self.repo.now()
                counts = Counter(
                    e.status if e.checked_at and e.checked_at <= observed else "unverified"
                    for e in entries
                )
                unchecked = len(availability.unchecked_ids)
                failed = len(availability.failed_ids)
                unverified = counts["unverified"]
                report.status = dict(counts) | {
                    "selected": len(entries) + unchecked,
                    "processed": len(entries) - unverified,
                    "remaining": unchecked + unverified,
                    "unchecked": unchecked,
                    "failed": failed + unverified,
                    "unattempted": unchecked - failed,
                    "completed_batches": availability.batches,
                    "http_attempts": availability.attempts,
                }
                if unchecked:
                    errors.append(availability.outcome.value)
                if unverified:
                    errors.append("unverified_status")
                entries.extend(
                    StatusEntry(id=i, status="unknown", checked_at=None)
                    for i in availability.failed_ids
                )
            report.errors = tuple(dict.fromkeys(errors))
            if not errors and not any(
                report.writes.get(s) for s in ("permission_denied", "conflicting", "rejected")
            ):
                report.outcome = "complete" if feed.listings else "empty"
            elif feed.listings or any(q.complete for q in feed.queries):
                report.outcome = "partial"
            else:
                report.outcome = "rate_limited" if "rate_limited" in errors else "failed"
            with self.repo.db.transaction() as conn:
                self.fence(conn, owner)
                self.repo.write_status(conn, entries)
                if report.outcome in ("complete", "empty", "partial"):
                    report.removed = prune(self.repo, conn)
                report.seconds = perf_counter() - started
                self.finish(
                    conn,
                    owner,
                    report,
                    provider_delay=discovery.jobicy_pacer.remaining_delay(discovery.clock()),
                )
        except LeaseLost:
            report.outcome = "interrupted"
            report.errors = ("lease_lost",)
        except Exception:
            report.outcome = "failed"
            report.errors = ("sync_error",)
            report.seconds = perf_counter() - started
            with self.repo.db.transaction() as conn:
                self.finish(conn, owner, report)
            raise
        return report
