from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from careermatch.providers.jobicy.config import TURKEY_TECH
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.storage import database
from careermatch.storage.database import Database, StorageConfig, StorageError
from careermatch.storage.maintenance import cleanup, statistics
from careermatch.storage.repository import JobRepository
from careermatch.storage.sync import SyncCoordinator


@pytest.mark.parametrize(
    "settings",
    [
        {"minimum_seconds": 3599},
        {"target_seconds": 3599},
        {"target_seconds": 3600, "minimum_seconds": 7200},
        {"busy_timeout_ms": 0},
        {"timeout_seconds": -1},
        {"job_days": -1},
        {"dimension": 383},
        {"mode": "other"},
        {"path": "http://example.invalid/db"},
        {"unknown_setting": True},
    ],
)
def test_invalid_config(settings):
    with pytest.raises(ValueError):
        StorageConfig(**settings)


def test_migration_and_open_safety(storage_repo, tmp_path, monkeypatch):
    db = storage_repo.db
    db.initialize()
    assert db.integrity()
    with db.connection() as c:
        assert c.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert c.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == 1
    with pytest.raises(StorageError), db.transaction() as c:
        c.execute("INSERT INTO provenance VALUES('absent','emea','engineering',1,'a','b')")
    live = Database(StorageConfig(path=db.path))
    with pytest.raises(StorageError):
        live.initialize()
    new = Database(StorageConfig(path=tmp_path / "broken.sqlite3"))
    with monkeypatch.context() as patch:
        patch.setattr(database, "MIGRATIONS", (database.DDL + "INVALID SQL;",))
        with pytest.raises(StorageError):
            new.initialize()
    new.initialize()
    with new.transaction() as c:
        c.execute("UPDATE schema_migrations SET version=2")
    with pytest.raises(StorageError):
        new.initialize()


def test_lock_timeout_and_rollback(storage_repo):
    db = storage_repo.db
    other = Database(StorageConfig(path=db.path, mode="demo", busy_timeout_ms=20))
    with pytest.raises(RuntimeError), db.transaction() as c:
        c.execute("INSERT INTO revoked VALUES('jobicy')")
        with pytest.raises(StorageError), other.transaction():
            pass
        raise RuntimeError
    with db.connection() as c:
        assert c.execute("SELECT count(*) FROM revoked").fetchone()[0] == 0


def test_upsert_chronology_and_roundtrip(storage_repo, storage_listing, storage_clock):
    repo = storage_repo
    original = storage_listing()
    assert repo.upsert([original, original]) == {"inserted": 1, "unchanged": 1}
    initial = repo.get_job(original.job.identity)
    assert initial.listing == original and initial.from_cache
    assert repo.upsert([storage_listing(jobTitle="Different")]) == {"conflicting": 1}
    storage_clock[0] += timedelta(minutes=3)
    metadata = storage_listing(salaryMin=200)
    assert repo.upsert([metadata]) == {"updated": 1}
    current = JobRepository(Database(repo.db.config), now=repo.now).get_job(original.job.identity)
    assert current.first_seen == initial.first_seen and current.last_seen == storage_clock[0]
    assert current.input_hash == initial.input_hash and current.record_hash != initial.record_hash
    assert current.listing.metadata.salary.minimum == 200
    assert repo.upsert([original]) == {"older_observation": 1}
    assert repo.get_job(original.job.identity) == current
    storage_clock[0] += timedelta(seconds=1)
    assert repo.upsert([storage_listing(jobDescription="Design microservices.")]) == {"updated": 1}
    assert repo.get_job(original.job.identity).input_hash != current.input_hash
    assert repo.delete_job(original.job.identity) == 1
    assert not repo.list_jobs()


@pytest.mark.parametrize(
    "field,value",
    [
        ("source", "lever"),
        ("source", "greenhouse"),
        ("source_state", "live"),
        ("source_state", "cached"),
    ],
)
def test_permissions(storage_repo, storage_listing, field, value):
    row = storage_listing()
    row = row.model_copy(update={"job": row.job.model_copy(update={field: value})})
    assert storage_repo.upsert([row]) == {"permission_denied": 1}
    assert not storage_repo.list_jobs()


def test_denied_content_and_revocation(storage_repo, storage_listing):
    row = storage_listing()
    assert storage_repo.upsert([{"clean_text": "Private test CV"}]) == {"rejected": 1}
    assert storage_repo.upsert([row]) == {"inserted": 1}
    assert storage_repo.revoke_and_purge("jobicy") == 1
    assert not storage_repo.list_jobs()
    assert storage_repo.upsert([row]) == {"permission_denied": 1}
    assert SyncCoordinator(storage_repo).due() == "permission_denied"


def test_availability_lifecycle(storage_repo, storage_listing, storage_clock):
    repo = storage_repo
    row = storage_listing()
    repo.upsert([row])
    start = storage_clock[0]

    def observe(status, when):
        repo.observe([StatusEntry(id=1, status=status, checked_at=when)])

    def fresh():
        return repo.list_jobs(fresh_active=True)

    assert not fresh()
    observe("active", start + timedelta(days=1))
    assert not fresh()
    observe("active", start)
    observe("active", start)
    observe("unknown", None)
    assert fresh()[0].freshness.latest_attempt == "failed"
    storage_clock[0] += timedelta(seconds=21600)
    assert not fresh() and statistics(repo)["availability"]["stale"] == 1
    observe("closed", storage_clock[0])
    observe("active", start)
    observe("active", storage_clock[0])
    observe("unknown", None)
    repo.upsert([storage_listing()])
    assert repo.get_job(row.job.identity).freshness.status == "closed"
    storage_clock[0] += timedelta(seconds=1)
    observe("unknown", storage_clock[0])
    assert not fresh()
    storage_clock[0] += timedelta(seconds=1)
    observe("active", storage_clock[0])
    assert fresh()
    assert (
        sum(
            h["status"] == "active" and h["checked"] == start.isoformat(timespec="microseconds")
            for h in repo.history(row.job.identity)
        )
        == 1
    )


def test_retention_limits_and_cascades(storage_repo, storage_listing, storage_clock):
    repo = JobRepository(
        Database(StorageConfig(path=storage_repo.db.path, mode="demo", max_jobs=2)),
        now=storage_repo.now,
    )
    repo.upsert([storage_listing(1), storage_listing(2)])
    repo.observe([StatusEntry(id=1, status="active", checked_at=storage_clock[0])])
    storage_clock[0] += timedelta(seconds=2)
    repo.upsert([storage_listing(3)])
    assert [r.listing.job.external_id for r in repo.list_jobs()] == ["1", "3"]
    storage_clock[0] += timedelta(days=31)
    expected = cleanup(repo, dry_run=True)
    assert len(repo.list_jobs()) == 2 and expected["jobs"] == expected["provenance"] == 2
    assert expected == cleanup(repo, dry_run=False)
    assert repo.db.integrity() and not repo.list_jobs()


def test_atomic_leases_and_abandonment(storage_repo, storage_clock):
    sync = SyncCoordinator(storage_repo)
    with ThreadPoolExecutor(max_workers=4) as workers:
        results = list(workers.map(lambda _: sync.acquire(TURKEY_TECH), range(4)))
    owners = [owner for state, owner in results if state == "acquired"]
    assert len(owners) == 1 and sum(state == "already_running" for state, _ in results) == 3
    storage_clock[0] += timedelta(minutes=5)
    assert sync.due() == "deferred"
    storage_clock[0] += timedelta(minutes=55)
    assert sync.acquire(TURKEY_TECH)[0] == "acquired"
    with pytest.raises(StorageError), storage_repo.db.transaction() as c:
        sync.fence(c, owners[0])


def test_numeric_title_and_malformed_payload(storage_repo, storage_listing):
    numeric = storage_listing(jobTitle="123", jobDescription="")
    assert storage_repo.upsert([numeric]) == {"inserted": 1}
    assert storage_repo.list_jobs()[0].input_hash is None
    row = storage_listing(2)
    injected = row.job.model_copy(update={"description": "<img src=x onerror=bad>"})
    assert storage_repo.upsert([row.model_copy(update={"job": injected})]) == {"rejected": 1}
    with storage_repo.db.transaction() as c:
        c.execute("UPDATE jobs SET payload=?", ('{"profile_id":"private"}',))
    with pytest.raises(ValueError):
        storage_repo.list_jobs()


def test_independent_permissions(storage_repo, storage_listing, monkeypatch):
    from careermatch.storage import repository
    from careermatch.storage.embedding_cache import SQLiteJobCache
    from careermatch.storage.policy import Permissions

    row = storage_listing()
    assert storage_repo.upsert([row]) == {"inserted": 1}
    monkeypatch.setattr(
        repository,
        "permissions",
        lambda provider: Permissions(
            retrieve=True, process=True, persist=True, embeddings=False, display=False
        ),
    )
    assert not storage_repo.list_jobs() and storage_repo.get_job(row.job.identity) is None
    with pytest.raises(StorageError):
        SQLiteJobCache(storage_repo).lookup([row.job], "a" * 64)
    assert SyncCoordinator(storage_repo).due() == "due"


def test_actual_query_times_survive_dedup(storage_repo, storage_listing, storage_clock):
    from careermatch.providers.jobicy.adapter import deduplicate_feed

    first = storage_listing(jobDescription="An older and more detailed synthetic description.")
    start = storage_clock[0]
    storage_clock[0] += timedelta(seconds=3)
    second = storage_listing(jobDescription="New description.").model_copy(
        update={"queries": (TURKEY_TECH[1],)}
    )
    selected, _ = deduplicate_feed([first, second])
    with storage_repo.db.transaction() as conn:
        assert storage_repo.store_discovery(conn, selected, (first, second)) == {"inserted": 1}
        times = dict(conn.execute("SELECT geo,last_seen FROM provenance"))
    stored = storage_repo.get_job(first.job.identity)
    assert stored.first_seen == start and stored.last_seen == storage_clock[0]
    assert stored.listing.job == second.job and set(stored.listing.queries) == set(
        first.queries + second.queries
    )
    assert times == {
        "turkiye": start.isoformat(timespec="microseconds"),
        "anywhere": storage_clock[0].isoformat(timespec="microseconds"),
    }
    conflict = storage_listing(jobDescription="Different at same time.")
    with storage_repo.db.transaction() as conn:
        assert storage_repo.store_discovery(conn, selected, (second, conflict)) == {
            "conflicting": 1
        }
    assert storage_repo.get_job(first.job.identity) == stored


def test_retention_and_availability_are_independent(storage_repo, storage_listing, storage_clock):
    row = storage_listing()
    storage_repo.upsert([row])
    storage_clock[0] += timedelta(days=30)
    storage_repo.observe([StatusEntry(id=1, status="active", checked_at=storage_clock[0])])
    assert storage_repo.get_job(row.job.identity).freshness.fresh_active
    assert not storage_repo.list_jobs(fresh_active=True)
    with storage_repo.db.connection() as conn:
        assert not storage_repo.status_due(conn, 100)
    assert statistics(storage_repo)["availability"]["retention_due"] == 1
