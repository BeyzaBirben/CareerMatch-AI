import asyncio
from datetime import timedelta

import httpx
import pytest

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.providers import BoardCatalog, JobDiscoveryService, ProviderRegistry
from careermatch.providers.jobicy.config import TURKEY_TECH, JobicyConfig, JobicyLimits
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.storage.database import Database, StorageConfig, load_config
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.repository import JobRepository
from careermatch.storage.sync import SyncCoordinator, SyncReport

pytestmark = pytest.mark.usefixtures("offline_provider_http")


@pytest.fixture
def sync_transport(storage_repo, storage_clock):
    tick = [0.0]
    requests = []
    batches = []

    async def sleep(delay):
        tick[0] += delay

    def run(*, budget=18, deadline=60, status_response=None, check_count=None, repo=storage_repo):
        def handler(request):
            requests.append(tick[0])
            body = {"apiVersion": "2.2.22", "statusCode": 200, "success": True}
            if request.url.path == "/api/jobs":
                params = dict(request.url.params)
                return httpx.Response(
                    200,
                    json=body
                    | {
                        "jobCount": 0,
                        "lastUpdate": "",
                        "hasMore": False,
                        "nextCursor": None,
                        "jobs": [],
                        "documentationUrl": "https://jobicy.com/jobs-rss-feed",
                        "appliedFilters": params | {"count": int(params["count"])},
                    },
                )
            ids = tuple(map(int, request.url.params["ids"].split(",")))
            batches.append(ids)
            if status_response and (response := status_response(ids, len(batches))) is not None:
                return response
            return httpx.Response(
                200,
                json=body
                | {
                    "checkedAt": storage_clock[0].isoformat(),
                    "count": len(ids),
                    "jobs": [{"id": i, "status": "active"} for i in ids],
                },
            )

        service = JobDiscoveryService(
            ProviderRegistry(BoardCatalog(boards=[])),
            transport=httpx.MockTransport(handler),
            clock=lambda: tick[0],
            sleeper=sleep,
            now=repo.now,
        )
        config = JobicyConfig(limits=JobicyLimits(max_attempts=budget, deadline_seconds=deadline))
        return asyncio.run(
            SyncCoordinator(repo).run(
                service, config, queries=TURKEY_TECH[:1], check_count=check_count
            )
        )

    return run, requests, batches


@pytest.mark.parametrize(
    "size, budget, deadline, fail, sent, processed, failed",
    [
        (128, 18, 60, False, [100, 28], 128, 0),
        (128, 2, 60, False, [100], 100, 0),
        (128, 18, 2, False, [100], 100, 0),
        (228, 18, 60, True, [100, 100], 100, 100),
        (305, 18, 60, False, [100, 100, 100], 300, 0),
    ],
)
def test_bounded_status_pass(
    storage_repo,
    storage_clock,
    storage_listing,
    sync_transport,
    size,
    budget,
    deadline,
    fail,
    sent,
    processed,
    failed,
):
    repo = storage_repo
    repo.upsert(storage_listing(i) for i in range(1, size + 1))
    start = storage_clock[0]
    if fail:
        repo.observe(
            StatusEntry(id=i, status="active", checked_at=start) for i in range(1, size + 1)
        )
        storage_clock[0] += timedelta(hours=4)
    run, requests, batches = sync_transport
    report = run(
        budget=budget,
        deadline=deadline,
        status_response=lambda ids, n: httpx.Response(403) if fail and n == 2 else None,
    )
    selected = min(size, 300)
    remaining = selected - processed
    assert list(map(len, batches)) == sent
    assert len(requests) == report.attempts == 1 + len(sent)
    assert all(right - left >= 1 for left, right in zip(requests, requests[1:], strict=False))
    assert report.outcome == ("partial" if remaining else "empty")
    assert report.status["selected"] == selected and report.status["processed"] == processed
    assert report.status["remaining"] == remaining and report.status["failed"] == failed
    assert report.status["unattempted"] == remaining - failed
    assert report.status["completed_batches"] == (processed + 99) // 100
    assert report.status["http_attempts"] == len(sent)
    if fail:
        failed_id = f"jobicy:{batches[1][0]}"
        assert repo.get_job(failed_id).freshness.latest_attempt == "failed"
        assert repo.get_job(failed_id).freshness.checked == start
        assert len(repo.list_jobs(500, fresh_active=True)) == size
        storage_clock[0] += timedelta(hours=2)
    assert len(repo.list_jobs(500, fresh_active=True)) == processed
    rows = repo.list_jobs(500)
    if not fail:
        assert (
            sum(row.freshness.verification == "never_checked" for row in rows) == size - processed
        )
    else:
        assert sum(row.freshness.latest_attempt == "failed" for row in rows) == failed
        assert (
            sum(len(repo.history(row.listing.job.identity)) == 1 for row in rows)
            == size - selected + remaining - failed
        )


def test_proactive_and_fair_selection(storage_repo, storage_clock, storage_listing, sync_transport):
    run, _, batches = sync_transport
    repo = storage_repo
    start = storage_clock[0]
    repo.upsert(storage_listing(i) for i in range(1, 5))
    run(check_count=1)
    with repo.db.connection() as conn:
        assert batches[0][0] not in repo.status_due(conn, 10)
    for step in range(1, 4):
        storage_clock[0] = start + timedelta(hours=4 * step)
        repo.upsert([storage_listing(step + 4)])
        run(check_count=1)
    assert {b[0] for b in batches} == {1, 2, 3, 4}
    storage_clock[0] += timedelta(hours=4)
    run()
    assert set(batches[-1]) == set(range(1, 8))
    assert len(repo.list_jobs(fresh_active=True)) == 7


def test_four_hour_renewal_prevents_gap_and_handles_retry(
    storage_repo, storage_clock, storage_listing, sync_transport
):
    run, requests, batches = sync_transport
    storage_repo.upsert([storage_listing()])
    run()
    start = storage_clock[0]
    storage_clock[0] += timedelta(hours=4) - timedelta(seconds=1)
    assert run().outcome == "deferred"
    storage_clock[0] += timedelta(seconds=1)
    report = run(
        status_response=lambda ids, n: (
            httpx.Response(429, headers={"Retry-After": "3"}) if n == 2 else None
        )
    )
    assert batches == [(1,), (1,), (1,)]
    assert requests[-1] - requests[-2] >= 3 and report.attempts == 3
    assert report.status["processed"] == 1 and report.status["http_attempts"] == 2
    storage_clock[0] = start + timedelta(hours=6)
    assert len(storage_repo.list_jobs(fresh_active=True)) == 1
    storage_clock[0] = start + timedelta(hours=10)
    assert not storage_repo.list_jobs(fresh_active=True)


def test_legacy_cooldown_and_embeddings(
    storage_repo, storage_clock, storage_listing, semantic_backend
):
    defaults = load_config()
    assert (
        defaults.target_seconds,
        defaults.minimum_seconds,
        defaults.active_ttl_seconds,
        defaults.max_status_batches,
    ) == (14400, 3600, 21600, 3)
    old = StorageConfig(path=storage_repo.db.path, mode="demo", target_seconds=21600)
    repo = JobRepository(Database(old), now=storage_repo.now)
    row = storage_listing()
    repo.upsert([row])
    repo.observe([StatusEntry(id=1, status="active", checked_at=storage_clock[0])])
    cache = SQLiteJobCache(repo)
    encoder = SemanticEncoder(backend=semantic_backend, batch_cache=cache)
    vector = encoder.encode_jobs([row.job])[0].vector.copy()
    coordinator = SyncCoordinator(repo)
    _, owner = coordinator.acquire(TURKEY_TECH)
    with repo.db.transaction() as conn:
        coordinator.finish(conn, owner, SyncReport("complete"))
    previous = repo.history(row.job.identity)
    storage_clock[0] += timedelta(hours=4)
    config = StorageConfig(path=repo.db.path, mode="demo")
    db = Database(config)
    db.initialize()
    reopened = JobRepository(db, now=storage_repo.now)
    assert (
        SyncCoordinator(reopened).due() == "deferred"
        and reopened.history(row.job.identity) == previous
    )
    assert reopened.get_job(row.job.identity).listing == row
    encoder.batch_cache = SQLiteJobCache(reopened)
    assert (encoder.encode_jobs([row.job])[0].vector == vector).all()
    assert encoder.batch_cache.metrics.encoder_calls == 0 and db.integrity()
    storage_clock[0] += timedelta(hours=2)
    assert SyncCoordinator(reopened).due() == "due"


@pytest.mark.parametrize("value", [0, 6, True])
def test_invalid_batch_limit(value):
    with pytest.raises(ValueError):
        StorageConfig(max_status_batches=value)
