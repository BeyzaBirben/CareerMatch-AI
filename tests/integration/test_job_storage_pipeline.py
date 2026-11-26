import asyncio
from datetime import timedelta

import httpx
import numpy as np
import pytest

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.providers import BoardCatalog, JobDiscoveryService, ProviderRegistry
from careermatch.providers.jobicy.config import JobicyConfig
from careermatch.storage.database import Database
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.repository import JobRepository
from careermatch.storage.sync import SyncCoordinator

pytestmark = pytest.mark.usefixtures("offline_provider_http")


def test_sync_restart_partial_empty_failure_and_status_fairness(storage_repo, storage_clock):
    phase = ["complete"]
    requests = []
    tick = [0.0]

    async def sleep(delay):
        tick[0] += delay

    def handle(request):
        requests.append((tick[0], str(request.url)))
        params = dict(request.url.params)
        if request.url.path.endswith("/status"):
            ids = list(map(int, params["ids"].split(",")))
            return httpx.Response(
                200,
                json={
                    "apiVersion": "2.2.22",
                    "statusCode": 200,
                    "success": True,
                    "checkedAt": storage_clock[0].isoformat(),
                    "count": len(ids),
                    "jobs": [{"id": i, "status": "active"} for i in ids],
                },
            )
        if phase[0] == "failed" or (phase[0] == "partial" and params["geo"] == "emea"):
            return httpx.Response(403)
        ids = [] if phase[0] == "empty" else [1, 2, 3]
        if phase[0] == "partial":
            ids = [4]
        rows = [
            {
                "id": i,
                "jobTitle": "Backend Developer",
                "companyName": "Synthetic",
                "url": f"https://jobicy.com/jobs/{i}-sample",
                "jobGeo": "Anywhere",
                "jobDescription": "<p>Required skills: Python.</p>",
            }
            for i in ids
        ]
        return httpx.Response(
            200,
            json={
                "apiVersion": "2.2.22",
                "statusCode": 200,
                "success": True,
                "jobs": rows,
                "jobCount": len(rows),
                "lastUpdate": "",
                "nextCursor": None,
                "hasMore": False,
                "documentationUrl": "https://jobicy.com/jobs-rss-feed",
                "appliedFilters": params | {"count": int(params["count"])},
            },
        )

    service = JobDiscoveryService(
        ProviderRegistry(BoardCatalog(boards=[])),
        transport=httpx.MockTransport(handle),
        clock=lambda: tick[0],
        sleeper=sleep,
        now=storage_repo.now,
    )
    repo = storage_repo

    def sync():
        return asyncio.run(SyncCoordinator(repo).run(service, JobicyConfig(), check_count=1))

    first = sync()
    assert first.outcome == "complete" and first.raw == 9 and first.duplicates == 6
    assert first.writes == {"inserted": 3} and first.attempts == len(requests) == 4
    repo = JobRepository(Database(repo.db.config), now=repo.now)
    assert len(repo.list_jobs()) == 3 and sync().outcome == "deferred" and len(requests) == 4
    assert len(repo.get_job("jobicy:1").listing.queries) == 3
    storage_clock[0] += timedelta(hours=6)
    assert sync().writes == {"unchanged": 3}
    checked = [url.split("ids=")[1] for _, url in requests if "/status" in url]
    assert len(set(checked)) == 2
    for result in ("partial", "empty", "failed"):
        storage_clock[0] += timedelta(hours=6)
        phase[0] = result
        assert sync().outcome == result
        assert len(repo.list_jobs()) == 4
        assert all(row.freshness.status != "closed" for row in repo.list_jobs())
    assert all(b[0] - a[0] >= 0.999 for a, b in zip(requests, requests[1:], strict=False))


def test_stored_hybrid_matches_and_private_candidate(
    storage_repo, storage_listing, docx_factory, semantic_backend, caplog
):
    repo = storage_repo
    repo.upsert(
        [
            storage_listing(1),
            storage_listing(2, jobTitle="Data Analyst", jobDescription="SQL analytics"),
        ]
    )
    cache = SQLiteJobCache(repo)
    encoder = SemanticEncoder(backend=semantic_backend, batch_cache=cache)
    jobs = tuple(row.listing.job for row in repo.list_jobs())
    corpus, _, _ = load_evaluation_fixtures()
    ranker = HybridRanker(TfidfBaseline().fit(corpus), encoder)
    private = "PRIVATE_STORAGE_TEST candidate@example.invalid"
    candidate = create_candidate_profile(
        parse_resume(
            docx_factory(paragraphs=(private, "Built Python backend services with SQL.")),
            "synthetic.docx",
        )
    )
    cold = ranker.build_index(jobs)
    assert cache.metrics.encoder_calls == 1 and cache.metrics.stored == 2
    hits = ranker.rank(candidate, cold)
    reopened = JobRepository(Database(repo.db.config), now=repo.now)
    cache = SQLiteJobCache(reopened)
    encoder.batch_cache = cache
    warm = ranker.build_index(tuple(row.listing.job for row in reopened.list_jobs()))
    assert cache.metrics.hits == 2 and cache.metrics.encoder_calls == 0
    assert ranker.rank(candidate, warm) == hits
    assert np.array_equal(cold.semantic.matrix, warm.semantic.matrix)
    encoder.batch_cache = None
    assert ranker.rank(candidate, ranker.build_index(jobs)) == hits
    with repo.db.connection() as conn:
        dump = "\n".join(conn.iterdump())
        assert conn.execute("SELECT count(*) FROM embeddings").fetchone()[0] == 2
    for marker in (private, str(candidate.profile_id), "candidate@example.invalid"):
        assert marker not in dump and marker not in caplog.text


def test_server_cooldown_survives_restart(storage_repo, storage_clock):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(429, headers={"Retry-After": "10800"})

    service = JobDiscoveryService(
        ProviderRegistry(BoardCatalog(boards=[])),
        transport=httpx.MockTransport(handler),
        clock=lambda: 0.0,
        now=storage_repo.now,
    )
    result = asyncio.run(SyncCoordinator(storage_repo).run(service, JobicyConfig()))
    assert result.outcome == "rate_limited" and result.attempts == len(calls) == 1
    reopened = JobRepository(Database(storage_repo.db.config), now=storage_repo.now)
    storage_clock[0] += timedelta(hours=2)
    assert SyncCoordinator(reopened).due() == "deferred"
    storage_clock[0] += timedelta(hours=1)
    assert SyncCoordinator(reopened).due() == "due"
