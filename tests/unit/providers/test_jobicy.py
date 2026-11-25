import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from careermatch.providers import BoardCatalog, JobDiscoveryService, Outcome, ProviderRegistry
from careermatch.providers.http import RequestPacer
from careermatch.providers.jobicy.config import (
    FeedQuery,
    JobicyConfig,
    JobicyLimits,
    TaxonomyRequest,
)
from careermatch.providers.jobicy.eligibility import assess_geography
from careermatch.providers.jobicy.normalizer import normalize_jobicy
from careermatch.schemas import SearchFilters, SourceState

NOW = datetime(2026, 11, 25, tzinfo=UTC)
QUERY = FeedQuery(geo="turkiye", count=4)


def raw(identifier=1, **changes):
    values = {
        "id": identifier,
        "jobTitle": "Backend Developer",
        "url": f"https://jobicy.com/jobs/{identifier}-synthetic",
        "companyName": "Synthetic Employer",
        "jobGeo": "Türkiye",
        "jobDescription": "<h2>Requirements</h2><li>Python, C#, .NET, C++</li>",
        "jobType": ["Full-Time"],
        "jobIndustry": ["Software Engineering"],
        "pubDate": "2026-11-24T22:30:00+02:00",
    }
    return values | changes


def feed(request, listings=None, cursor=None, **changes):
    records = [] if listings is None else listings
    filters = dict(request.url.params)
    filters["count"] = int(filters["count"])
    data = dict(
        apiVersion="2.2.19",
        documentationUrl="https://jobicy.com/jobs-rss-feed",
        jobCount=len(records),
        lastUpdate="",
        nextCursor=cursor,
        hasMore=cursor is not None,
        appliedFilters=filters,
        jobs=records,
        statusCode=200,
        success=True,
    )
    return httpx.Response(200, json=data | changes)


def statuses(ids, entries):
    return httpx.Response(
        200,
        json=dict(
            apiVersion="2.2.19",
            checkedAt=NOW.isoformat(),
            count=len(ids),
            jobs=[{"id": i, "status": state} for i, state in entries],
            statusCode=200,
            success=True,
        ),
    )


@pytest.fixture
def service_factory(offline_provider_http):
    tick = [0.0]

    async def sleep(delay):
        tick[0] += delay

    def service(handler):
        return JobDiscoveryService(
            ProviderRegistry(BoardCatalog(boards=[])),
            transport=httpx.MockTransport(handler),
            clock=lambda: tick[0],
            sleeper=sleep,
            now=lambda: NOW,
        )

    return service, tick


@pytest.mark.parametrize(
    "options",
    [
        {"count": 0},
        {"count": 101},
        {"geo": "https://example.invalid"},
        {"industry": "devops"},
        {"tag": "private"},
        {"cursor": "fake"},
    ],
)
def test_invalid_query(options):
    with pytest.raises(ValueError):
        FeedQuery(**({"geo": "turkiye"} | options))


@pytest.mark.parametrize(
    "options",
    [
        {"pacing": 0.9},
        {"deadline_seconds": 0},
        {"max_attempts": 0},
        {"max_pages": True},
    ],
)
def test_invalid_limits(options):
    with pytest.raises(ValueError):
        JobicyLimits(**options)


@pytest.mark.parametrize(
    "options",
    [
        {"max_queries": 7},
        {"endpoint": "https://example.invalid"},
        {"access": "commercial"},
        {"api_key": "private"},
    ],
)
def test_invalid_settings(options):
    with pytest.raises(ValueError):
        JobicyConfig(**options)


def test_only_explicit_live_uses_the_real_transport(offline_provider_http):
    service = JobDiscoveryService(ProviderRegistry(BoardCatalog(boards=[])))
    with pytest.raises(ValueError):
        asyncio.run(service.fetch_jobicy([QUERY], JobicyConfig()))


def test_cursor_retry_and_cross_query_deduplication(service_factory):
    factory, tick = service_factory
    seen = []
    cursor = "opaque +/= &#?"

    def handler(request):
        seen.append((dict(request.url.params), tick[0]))
        assert request.url.host == "jobicy.com" and request.url.path == "/api/jobs"
        assert request.method == "GET" and not request.content
        assert "authorization" not in request.headers and "cookie" not in request.headers
        if len(seen) == 1:
            return feed(request, [raw()], cursor=cursor)
        if len(seen) == 2:
            return httpx.Response(429, headers={"Retry-After": "3"})
        return feed(request, [raw(1 if len(seen) == 4 else 2)])

    service = factory(handler)
    anywhere = FeedQuery(geo="anywhere", count=4)
    result = asyncio.run(service.fetch_jobicy([QUERY, anywhere], JobicyConfig()))
    assert [params.get("cursor") for params, _ in seen] == [None, cursor, cursor, None]
    assert seen[1][0] == seen[2][0]
    assert [entry[1] for entry in seen] == pytest.approx([0, 1.1, 4.1, 5.2])
    assert len(result.listings) == 2 and result.duplicates == 1 and result.attempts == 4
    assert result.listings[0].queries == (QUERY, anywhere)
    assert result.queries[0].stats.pages == 2
    assert all(item.job.source_state == "demo" for item in result.listings)


@pytest.mark.parametrize(
    "failure,outcome",
    [
        ("cursor", Outcome.REPEATED_CURSOR),
        ("page", Outcome.REPEATED_PAGE),
        ("missing", Outcome.INVALID_RESPONSE),
        ("expired", Outcome.BAD_REQUEST),
        ("method", Outcome.METHOD_NOT_ALLOWED),
        ("attempts", Outcome.ATTEMPT_LIMIT),
        ("pages", Outcome.PAGE_LIMIT),
    ],
)
def test_cursor_terminal_conditions_preserve_valid_jobs(service_factory, failure, outcome):
    factory, _ = service_factory

    def handler(request):
        if "cursor" not in request.url.params:
            return feed(request, [raw()], cursor="first")
        if failure == "expired":
            return httpx.Response(400)
        if failure == "method":
            return httpx.Response(405)
        if failure == "missing":
            return feed(request, [raw(2)], hasMore=True)
        return feed(request, [raw(1 if failure == "page" else 2)], cursor="first")

    limits = JobicyLimits(
        max_attempts=1 if failure == "attempts" else 18, max_pages=1 if failure == "pages" else 2
    )
    service = factory(handler)
    result = asyncio.run(service.fetch_jobicy([QUERY], JobicyConfig(limits=limits)))
    assert result.queries[0].outcome == outcome and result.listings


@pytest.mark.parametrize(
    "changes",
    [
        {"success": False},
        {"statusCode": 503},
        {"jobs": None},
        {"jobCount": 2},
        {"apiVersion": "PRIVATE_NOTICE"},
        {"appliedFilters": {"count": 4, "geo": "usa"}},
    ],
)
def test_invalid_feed_is_rejected(service_factory, changes):
    factory, _ = service_factory
    service = factory(lambda req: feed(req, [raw()], **changes))
    result = asyncio.run(service.fetch_jobicy([QUERY], JobicyConfig()))
    assert result.queries[0].outcome == Outcome.INVALID_RESPONSE and result.attempts == 1


@pytest.mark.parametrize(
    "mode,outcome",
    [
        ("empty", Outcome.EMPTY),
        ("invalid_json", Outcome.INVALID_RESPONSE),
        ("oversize", Outcome.RESPONSE_LIMIT),
        ("invalid_id", Outcome.INVALID_RECORDS),
    ],
)
def test_feed_payload_edges(service_factory, mode, outcome):
    factory, _ = service_factory

    def handler(req):
        if mode == "invalid_json":
            return httpx.Response(200, content=b"{", headers={"content-type": "application/json"})
        if mode == "oversize":
            return httpx.Response(200, json=["a" * 300])
        return feed(req, [] if mode == "empty" else [raw(), raw(True)])

    config = JobicyConfig(
        limits=JobicyLimits(max_response_bytes=128 if mode == "oversize" else 4096)
    )
    result = asyncio.run(factory(handler).fetch_jobicy([QUERY], config))
    assert result.queries[0].outcome == outcome
    assert len(result.listings) == int(mode == "invalid_id")


@pytest.mark.parametrize(
    "geo,text,target,expected",
    [
        ("Türkiye", "Build products", "Turkey", "compatible"),
        ("TR", "Build products", "Türkiye", "compatible"),
        ("Anywhere", "Build products", "TR", "compatible"),
        ("Anywhere", "Contact us only for questions.", "TR", "compatible"),
        ("Anywhere", "US-only", "TR", "incompatible"),
        ("EMEA", "Build products", "Türkiye", "compatible"),
        ("Europe", "Build products", "Türkiye", "unknown"),
        ("Germany, UK", "Build products", "Türkiye", "incompatible"),
        ("Germany / Turkey", "Build products", "Türkiye", "compatible"),
        (None, "Build products", "Türkiye", "unknown"),
        ("Anywhere", "Location: US only", "Türkiye", "incompatible"),
        ("Anywhere", "You must be based in the United States.", "Türkiye", "incompatible"),
        ("Anywhere", "Candidates must be based in Berlin.", "Türkiye", "unknown"),
        ("Türkiye", "Location: Germany only", "Türkiye", "unknown"),
        ("Germany", "You must be based in Türkiye.", "Türkiye", "unknown"),
    ],
)
def test_geo_eligibility(geo, text, target, expected):
    observed = normalize_jobicy(
        raw(jobGeo=geo, jobDescription=text), QUERY, NOW, SourceState.DEMO, 20000
    )
    assert assess_geography(observed, target).status == expected
    assert observed.job.country is None


def test_nested_paragraphs_keep_their_list_marker():
    result = normalize_jobicy(
        raw(
            jobDescription="<h2>Requirements</h2><ul>"
            "<li>\n  <p><strong>Python.</strong></p><p>Maintain services.</p></li>"
            "<li>\n  <p>Docker.</p></li></ul>"
            "<h3>Preferred Qualifications</h3><ul><li><p>Terraform.</p></li></ul>"
        ),
        QUERY,
        NOW,
        SourceState.DEMO,
        20000,
    )
    assert result.job.description == (
        "Requirements\n- Python.\nMaintain services.\n- Docker.\n"
        "Preferred Qualifications\n- Terraform."
    )
    assert result.job.description_quality == "full"


def test_normalizes_full_and_optional_metadata():
    result = normalize_jobicy(
        raw(
            jobType=["Part-Time", "Internship"],
            jobLevel="Senior",
            salaryMin=80000,
            salaryMax=100000,
            salaryCurrency="EUR",
            salaryPeriod="yearly",
        ),
        QUERY,
        NOW,
        SourceState.DEMO,
        20000,
    )
    assert result.job.posted_at.isoformat() == "2026-11-24T20:30:00+00:00"
    assert result.job.description == "Requirements\n- Python, C#, .NET, C++"
    assert result.job.employment_type == "unknown"
    assert result.metadata.employment_types == ("part_time", "internship")
    assert result.job.years_required is None and result.metadata.salary.currency == "EUR"
    assert result.job.identity == "jobicy:1" and result.job.work_mode == "remote"


@pytest.mark.parametrize(
    "description,excerpt,cap,quality",
    [
        ("", "Summary", 100, "snippet"),
        ("", "", 100, "missing"),
        ("Backend services " * 100, "", 40, "snippet"),
        ("<h2>Aranan Nitelikler</h2><p>İş</p>", "", 100, "full"),
    ],
)
def test_description_fallback_and_bad_optional_values(description, excerpt, cap, quality):
    result = normalize_jobicy(
        raw(
            jobDescription=description,
            jobExcerpt=excerpt,
            pubDate="2026-11-23T00:00:00",
            salaryMin=110,
            salaryMax=10,
            salaryCurrency="UNKNOWN",
            jobTitle="Hybrid Backend Developer",
        ),
        QUERY,
        NOW,
        SourceState.DEMO,
        cap,
    )
    assert result.job.description_quality == quality and result.job.posted_at is None
    assert result.metadata.salary is None and result.job.work_mode == "unknown"
    assert {
        "INVALID_SALARY_RANGE",
        "INVALID_PUBLICATION_TIMESTAMP",
        "CONTRADICTORY_WORK_MODE",
    } <= set(result.warnings)


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.invalid/jobs/1",
        "http://jobicy.com/jobs/1",
        "https://secret:pw@jobicy.com/jobs/1",
        "https://jobicy.com/api/jobs",
        "https://jobicy.com:8443/jobs/1",
        "https://jobicy.com/jobs/1?token=private",
    ],
)
def test_only_jobicy_listing_urls(url):
    with pytest.raises(ValueError):
        normalize_jobicy(raw(url=url), QUERY, NOW, SourceState.DEMO, 20000)


@pytest.mark.parametrize("failure", [False, True])
def test_batch_status_and_partial_retention(service_factory, failure):
    factory, _ = service_factory
    calls = []

    def handler(req):
        assert req.url.path == "/api/jobs/status"
        ids = list(map(int, req.url.params["ids"].split(",")))
        calls.append(ids)
        if len(calls) == 2 and failure:
            return httpx.Response(403)
        entries = [(i, ("active", "closed", "unknown")[i % 3]) for i in ids if i != 7]
        return statuses(ids, entries)

    ids = list(range(1, 102)) + [1, 2]
    result = asyncio.run(factory(handler).check_jobicy_statuses(ids, JobicyConfig()))
    assert list(map(len, calls)) == [100, 1]
    assert result.unchecked_ids == ((101,) if failure else ())
    by_id = {entry.id: entry for entry in result.entries}
    assert by_id[7].status == "unknown" and by_id[7].checked_at is None
    assert by_id[1].status == "closed" and by_id[1].checked_at == NOW
    assert by_id[3].status == "active" and by_id[2].status == "unknown"


def test_invalid_status_does_not_infer_closure(service_factory):
    factory, _ = service_factory
    service = factory(lambda _: statuses([1], [(1, "invalid")]))
    result = asyncio.run(service.check_jobicy_statuses([1], JobicyConfig()))
    assert (
        result.outcome == Outcome.INVALID_RESPONSE
        and not result.entries
        and result.unchecked_ids == (1,)
    )


def test_shared_pacer_between_instances_and_across_routes(service_factory):
    factory, tick = service_factory
    times = []

    def handler(req):
        times.append(tick[0])
        if req.url.path.endswith("/status"):
            return statuses([1], [(1, "active")])
        if req.url.params.get("get"):
            return httpx.Response(
                200, json={"locations": [{"geoID": 1, "geoName": "Türkiye", "geoSlug": "turkiye"}]}
            )
        return feed(req, [raw()])

    a, b = factory(handler), factory(handler)
    a.jobicy_pacer = b.jobicy_pacer = RequestPacer()

    async def exercise():
        result = await a.fetch_jobicy(
            [QUERY],
            JobicyConfig(),
            check_count=1,
            filters=SearchFilters(country="Türkiye", remote_only=True),
        )
        assert len(result.active_listings) == 1
        assert await b.jobicy_taxonomy(TaxonomyRequest(kind="locations"), JobicyConfig()) == (
            "turkiye",
        )

    asyncio.run(exercise())
    assert times == pytest.approx([0, 1.1, 2.2])


def test_retry_after_503_deadline_without_restart(service_factory):
    factory, _ = service_factory

    def handler(req):
        if "cursor" not in req.url.params:
            return feed(req, [raw()], cursor="first")
        return httpx.Response(503, headers={"Retry-After": "20"})

    config = JobicyConfig(limits=JobicyLimits(deadline_seconds=5))
    result = asyncio.run(factory(handler).fetch_jobicy([QUERY], config))
    assert (
        result.queries[0].outcome == Outcome.DEADLINE and result.attempts == 2 and result.listings
    )
