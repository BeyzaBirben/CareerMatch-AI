import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from careermatch.matching.embeddings.exceptions import EmbeddingError
from careermatch.matching.embeddings.preprocessing import job_passage
from careermatch.providers.jobicy.config import FeedQuery
from careermatch.providers.jobicy.models import FeedListing, StatusEntry
from careermatch.providers.normalization import MARKUP
from careermatch.schemas import CanonicalJob
from careermatch.storage.database import Database, StorageError, canonical_json, stamp
from careermatch.storage.freshness import Freshness, assess
from careermatch.storage.policy import permissions

VISIBLE = "provider='jobicy' AND provider NOT IN (SELECT provider FROM revoked)"
FRESH = "status='active' AND checked>? AND checked<=? AND last_seen>?"
ORDER = " ORDER BY published DESC,id"
READ = """SELECT jobs.*,(SELECT json_group_array(json_object('geo',geo,'industry',industry,
    'count',page_size)) FROM (SELECT * FROM provenance WHERE job=jobs.id
    ORDER BY geo,industry,page_size)) AS queries FROM jobs WHERE """


def digest(value: str | bytes) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def passage_hash(job: CanonicalJob, limit: int = 100000) -> str:
    return digest(job_passage(job, limit))


def bounded(limit: int, maximum: int = 10000) -> int:
    if type(limit) is not int or not 1 <= limit <= maximum:
        raise StorageError("Invalid operation limit.")
    return limit


@dataclass(frozen=True, repr=False)
class StoredJob:
    listing: FeedListing
    first_seen: datetime
    last_seen: datetime
    freshness: Freshness
    record_hash: str
    input_hash: str | None
    from_cache: bool = True


class JobRepository:
    def __init__(self, db: Database, *, now: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self.db = db
        self.now = now

    def window(self, now: datetime | None = None) -> tuple[str, str, str]:
        now = now or self.now()
        return (
            stamp(now - timedelta(seconds=self.db.config.active_ttl_seconds)),
            stamp(now),
            self.retention_cutoff(now),
        )

    def retention_cutoff(self, now: datetime) -> str:
        return stamp(now - timedelta(days=self.db.config.job_days))

    def allowed(self, conn: sqlite3.Connection, provider: str, action: str) -> bool:
        return bool(
            getattr(permissions(provider), action)
            and not conn.execute("SELECT 1 FROM revoked WHERE provider=?", (provider,)).fetchone()
        )

    def upsert(self, listings: Iterable[FeedListing]) -> Counter[str]:
        with self.db.transaction() as conn:
            return self.write_batch(conn, listings)

    def write_batch(
        self, conn: sqlite3.Connection, listings: Iterable[FeedListing]
    ) -> Counter[str]:
        counts = Counter()
        for index, listing in enumerate(listings):
            bounded(index + 1)
            try:
                listing = FeedListing.model_validate(listing)
            except ValueError:
                counts["rejected"] += 1
                continue
            counts[self._write(conn, listing)] += 1
        if counts["inserted"] or counts["updated"] or counts["unchanged"]:
            self.trim_jobs(conn)
        return counts

    def store_discovery(
        self,
        conn: sqlite3.Connection,
        selected: tuple[FeedListing, ...],
        observations: tuple[FeedListing, ...],
    ) -> Counter[str]:
        versions = defaultdict(list)
        for item in observations:
            versions[item.job.identity].append(item)
        counts = Counter()
        for selection in selected:
            group = versions[selection.job.identity]
            latest_time = max(item.job.fetched_at for item in group)
            latest = [item for item in group if item.job.fetched_at == latest_time]
            newest = latest[0].job
            conflicting_source = any(
                item.job.company
                and newest.company
                and item.job.company != newest.company
                and item.job.url != newest.url
                for item in group
            )
            if conflicting_source or len({(item.job, item.metadata) for item in latest}) != 1:
                counts["conflicting"] += 1
                continue
            row = FeedListing(
                job=latest[0].job, metadata=latest[0].metadata, warnings=selection.warnings
            )
            result = self._write(conn, row)
            counts[result] += 1
            if result in ("inserted", "updated", "unchanged", "older_observation"):
                first = stamp(min(item.job.fetched_at for item in group))
                conn.execute(
                    "UPDATE jobs SET first_seen=min(first_seen,?) WHERE id=?",
                    (first, row.job.identity),
                )
                for item in group:
                    self._provenance(conn, item)
        if counts["inserted"]:
            self.trim_jobs(conn)
        return counts

    @staticmethod
    def _provenance(conn: sqlite3.Connection, listing: FeedListing) -> None:
        seen = stamp(listing.job.fetched_at)
        conn.executemany(
            """INSERT INTO provenance VALUES(?,?,?,?,?,?) ON CONFLICT
            (job,geo,industry,page_size) DO UPDATE SET
            first_seen=min(first_seen,excluded.first_seen),
            last_seen=max(last_seen,excluded.last_seen)""",
            [
                (listing.job.identity, q.geo, q.industry, q.count, seen, seen)
                for q in listing.queries
            ],
        )

    def _write(self, conn: sqlite3.Connection, listing: FeedListing) -> str:
        job = listing.job
        if job.source_state != self.db.config.mode or not all(
            self.allowed(conn, job.source, action) for action in ("process", "persist")
        ):
            return "permission_denied"
        url = job.url
        if (
            not url
            or url.scheme != "https"
            or url.host != "jobicy.com"
            or url.port not in (443, None)
            or not re.fullmatch(r"/jobs/[A-Za-z0-9][A-Za-z0-9_-]{0,400}/?", url.path or "")
            or url.query
            or url.fragment
            or not re.fullmatch(r"[1-9][0-9]{0,15}", job.external_id)
            or int(job.external_id) > 9007199254740991
            or MARKUP.search(job.description)
        ):
            return "rejected"
        seen = stamp(job.fetched_at)
        if seen > stamp(self.now()):
            return "rejected"
        body = listing.model_dump(mode="json", exclude={"queries"})
        payload = canonical_json(body)
        if len(payload.encode()) > 1048576:
            return "rejected"
        del body["job"]["fetched_at"]
        record = digest(canonical_json(body))
        old = conn.execute(
            "SELECT last_seen,record_hash,payload,input_hash FROM jobs WHERE id=?", (job.identity,)
        ).fetchone()
        if old and record != old["record_hash"]:
            previous = json.loads(old["payload"])["job"]
            if seen == old["last_seen"] or (
                previous["company"]
                and job.company
                and previous["company"] != job.company
                and previous["url"] != str(url)
            ):
                return "conflicting"
        if old and seen < old["last_seen"]:
            conn.execute(
                "UPDATE jobs SET first_seen=min(first_seen,?) WHERE id=?", (seen, job.identity)
            )
            self._provenance(conn, listing)
            return "older_observation"
        try:
            input_hash = passage_hash(job)
        except EmbeddingError:
            input_hash = None
        conn.execute(
            """INSERT INTO jobs(id,provider,payload,record_hash,input_hash,first_seen,
            last_seen,published) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
            payload=excluded.payload,record_hash=excluded.record_hash,input_hash=excluded.input_hash,
            last_seen=excluded.last_seen,published=excluded.published""",
            (
                job.identity,
                job.source,
                payload,
                record,
                input_hash,
                seen,
                seen,
                stamp(job.posted_at) if job.posted_at else None,
            ),
        )
        if old and old["input_hash"] != input_hash:
            conn.execute("DELETE FROM embeddings WHERE job=?", (job.identity,))
        self._provenance(conn, listing)
        if old is None:
            return "inserted"
        return "unchanged" if old["record_hash"] == record else "updated"

    def trim_jobs(self, conn: sqlite3.Connection, limit: int | None = None) -> int:
        excess = conn.execute(
            "SELECT max(0,count(*)-?) FROM jobs", (self.db.config.max_jobs,)
        ).fetchone()[0]
        if limit is not None:
            excess = min(excess, limit)
        if excess:
            conn.execute(
                f"""DELETE FROM jobs WHERE id IN (SELECT id FROM jobs ORDER BY
                CASE WHEN {FRESH} THEN 1 ELSE 0 END,last_seen,id LIMIT ?)""",
                (*self.window(), excess),
            )
        return excess

    def _stored(self, row: sqlite3.Row, now: datetime) -> StoredJob:
        listing = FeedListing.model_validate(
            json.loads(row["payload"])
            | {"queries": [FeedQuery.model_validate(q) for q in json.loads(row["queries"])]}
        )
        if listing.job.identity != row["id"] or listing.job.source_state != self.db.config.mode:
            raise StorageError("Stored identity or provenance mismatch.")
        freshness = assess(
            row["status"],
            row["checked"],
            row["attempt_outcome"],
            now,
            self.db.config.active_ttl_seconds,
        )
        return StoredJob(
            listing,
            datetime.fromisoformat(row["first_seen"]),
            datetime.fromisoformat(row["last_seen"]),
            freshness,
            row["record_hash"],
            row["input_hash"],
        )

    @contextmanager
    def fresh_snapshot(self) -> Iterator[tuple[datetime, int, Iterator[StoredJob | None]]]:
        with self.db.connection() as conn:
            conn.execute("BEGIN")
            now = self.now()
            if not all(self.allowed(conn, "jobicy", op) for op in ("process", "display")):
                yield now, 0, iter(())
                return
            stored = conn.execute("SELECT count(*) FROM jobs WHERE " + VISIBLE).fetchone()[0]
            rows = conn.execute(READ + VISIBLE + " AND " + FRESH, self.window(now))

            def validated() -> Iterator[StoredJob | None]:
                for row in rows:
                    try:
                        item = self._stored(row, now)
                    except (ValueError, TypeError, KeyError, OverflowError):
                        yield None
                        continue
                    if item.freshness.fresh_active:
                        yield item

            yield now, stored, validated()

    def get_job(self, identity: str) -> StoredJob | None:
        with self.db.connection() as conn:
            if not self.allowed(conn, "jobicy", "display"):
                return None
            row = conn.execute(READ + VISIBLE + " AND id=?", (identity,)).fetchone()
            return self._stored(row, self.now()) if row else None

    def list_jobs(self, limit: int = 100, *, fresh_active: bool = False) -> tuple[StoredJob, ...]:
        with self.db.connection() as conn:
            if not self.allowed(conn, "jobicy", "display"):
                return ()
            condition = " AND " + FRESH if fresh_active else ""
            now = self.now()
            args = self.window(now) if fresh_active else ()
            rows = conn.execute(
                READ + VISIBLE + condition + ORDER + " LIMIT ?", (*args, bounded(limit))
            )
            results = (self._stored(row, now) for row in rows)
            return tuple(
                item for item in results if not fresh_active or item.freshness.fresh_active
            )

    def status_due(self, conn: sqlite3.Connection, limit: int) -> tuple[int, ...]:
        now = self.now()
        config = self.db.config
        stale = now - timedelta(seconds=config.active_ttl_seconds)
        renewal = min(now, stale + timedelta(seconds=config.target_seconds + 300))
        aged = now - timedelta(seconds=2 * max(config.target_seconds, config.active_ttl_seconds))
        rows = conn.execute(
            "SELECT id FROM jobs WHERE "
            + VISIBLE
            + """
            AND last_seen>? AND (checked IS NULL OR checked<=? OR (status='active' AND checked<=?))
            ORDER BY CASE WHEN coalesce(attempted,first_seen)<=? THEN 0
                          WHEN attempted IS NULL THEN 1
                          WHEN checked<=? THEN 2
                          WHEN status='active' THEN 3 ELSE 4 END,
                     coalesce(attempted,first_seen),attempted IS NOT NULL,first_seen,id LIMIT ?""",
            (
                self.retention_cutoff(now),
                stamp(stale),
                stamp(renewal),
                stamp(aged),
                stamp(stale),
                bounded(limit, config.status_id_limit),
            ),
        )
        return tuple(int(row[0].split(":", 1)[1]) for row in rows)

    def observe(self, entries: Iterable[StatusEntry]) -> None:
        with self.db.transaction() as conn:
            self.write_status(conn, entries)

    def write_status(self, conn: sqlite3.Connection, entries: Iterable[StatusEntry]) -> None:
        now = stamp(self.now())
        for index, entry in enumerate(entries):
            bounded(index + 1)
            entry = StatusEntry.model_validate(entry)
            identity = f"jobicy:{entry.id}"
            old = conn.execute(
                "SELECT status,checked FROM jobs WHERE id=? AND " + VISIBLE, (identity,)
            ).fetchone()
            if old is None:
                continue
            checked = stamp(entry.checked_at) if entry.checked_at else None
            valid = checked is not None and checked <= now
            outcome = "verified" if valid else "failed"
            conn.execute(
                """INSERT OR IGNORE INTO status_history VALUES(?,?,?,?,?)""",
                (identity, entry.status if checked else None, checked, now, outcome),
            )
            conn.execute(
                """UPDATE jobs SET attempted=?,attempt_outcome=? WHERE id=?
                         AND (attempted IS NULL OR attempted<=?)""",
                (now, outcome, identity, now),
            )
            if not valid:
                continue
            priority = {"active": 0, "unknown": 1, "closed": 2}
            if old["checked"] and (
                old["checked"] > checked
                or (old["checked"] == checked and priority[old["status"]] >= priority[entry.status])
            ):
                continue
            conn.execute(
                "UPDATE jobs SET status=?,checked=?,observed=? WHERE id=?",
                (entry.status, checked, now, identity),
            )
            if entry.status == "closed":
                conn.execute("DELETE FROM embeddings WHERE job=?", (identity,))

    def history(self, identity: str, limit: int = 100) -> tuple[dict, ...]:
        with self.db.connection() as conn:
            return tuple(
                dict(row)
                for row in conn.execute(
                    """SELECT status,checked,observed,outcome
                FROM status_history WHERE job=?
                ORDER BY observed DESC,checked DESC,status LIMIT ?""",
                    (identity, bounded(limit)),
                )
            )

    def delete_job(self, identity: str) -> int:
        with self.db.transaction() as conn:
            return conn.execute("DELETE FROM jobs WHERE id=?", (identity,)).rowcount

    def revoke_and_purge(self, provider: str) -> int:
        with self.db.transaction() as conn:
            conn.execute("INSERT OR IGNORE INTO revoked VALUES(?)", (provider,))
            return conn.execute("DELETE FROM jobs WHERE provider=?", (provider,)).rowcount
