from datetime import UTC, datetime

import httpx
import pytest

from careermatch.providers import Outcome
from careermatch.providers.normalization import INPUT_LIMIT, sanitize
from careermatch.providers.records import normalize_record
from careermatch.providers.selection import FilterOutcome, deduplicate, filter_job
from careermatch.schemas import CanonicalJob, SearchFilters, SourceState

NOW = datetime(2026, 11, 25, tzinfo=UTC)


def lever(key="one", **details):
    return dict(
        id=key, text="Backend Developer", hostedUrl=f"https://example.invalid/jobs/{key}", **details
    )


def greenhouse(key=1, **details):
    return dict(
        id=key,
        title="Backend Developer",
        absolute_url=f"https://example.invalid/gh/{key}",
        **details,
    )


def test_lever_description_and_known_metadata(board):
    raw = lever(
        descriptionPlain="Introduction",
        descriptionBodyPlain="Introduction",
        additionalPlain="Closing",
        country="tr",
        workplaceType="hybrid",
        createdAt=123,
        categories={
            "location": "Istanbul",
            "allLocations": ["Istanbul", "Ankara"],
            "commitment": "Permanent Full-Time",
        },
        lists=[
            {"text": "Requirements", "content": "<li>Python</li><li>REST API</li>"},
            {"text": "Preferred Qualifications", "content": "<li>C++ &amp; C#</li>"},
        ],
    )
    job, notes = normalize_record(board(), raw, NOW, SourceState.DEMO, 20000)
    assert job.description.count("Introduction") == 1
    assert "Requirements\n- Python\n- REST API" in job.description
    assert "Preferred Qualifications\n- C++ & C#" in job.description
    assert job.description.endswith("Closing") and job.description_quality == "full"
    assert job.company == "Synthetic Employer" and job.location_text == "Istanbul / Ankara"
    assert job.country == "TR" and job.work_mode == "hybrid" and job.employment_type == "full_time"
    assert job.posted_at is job.updated_at is job.city is None
    assert job.fetched_at == NOW and not notes


@pytest.mark.parametrize(
    "mode,expected", [("remote", "remote"), ("on-site", "onsite"), ("invalid", "unknown")]
)
def test_lever_optional_fields_and_html_fallback(board, mode, expected):
    job, _ = normalize_record(
        board(),
        lever(description="<p>Good &amp; safe</p>", workplaceType=mode),
        NOW,
        SourceState.DEMO,
        100,
    )
    assert job.description == "Good & safe" and job.work_mode == expected
    assert job.country is None and job.employment_type == "unknown"
    assert job.description_quality == "full"


@pytest.mark.parametrize(
    "value",
    [
        "ftp://example.invalid/x",
        "https://p:q@example.invalid",
        "javascript:alert(1)",
        "https://example.invalid/?token=opaque",
        None,
    ],
)
def test_invalid_posting_links(board, value):
    raw = lever() | {"hostedUrl": value}
    with pytest.raises(ValueError):
        normalize_record(board(), raw, NOW, SourceState.DEMO, 100)


def test_greenhouse_encoded_content_dates_and_post_identity(board):
    raw = greenhouse(
        content=(
            "&amp;lt;h2&amp;gt;Aranan Nitelikler&amp;lt;/h2&amp;gt;"
            "&amp;lt;ul&amp;gt;&amp;lt;li&amp;gt;Python&amp;lt;/li&amp;gt;&amp;lt;/ul&amp;gt;"
        ),
        updated_at="2026-11-25T03:00:00+03:00",
        location={"name": "İstanbul"},
        departments=[{"name": "Engineering"}],
        offices=[{"name": "Türkiye"}],
        internal_job_id=567,
        first_published="2026-11-22T00:00:00Z",
        metadata=[{"name": "remote", "value": True}],
    )
    job, notes = normalize_record(board("greenhouse"), raw, NOW, SourceState.DEMO, 1000)
    assert job.description == "Aranan Nitelikler\n- Python"
    assert job.updated_at == NOW and job.posted_at is None and not notes
    assert job.location_text == "İstanbul" and job.country is None and job.work_mode == "unknown"
    same_internal, _ = normalize_record(
        board("greenhouse"), raw | {"id": 2}, NOW, SourceState.DEMO, 1000
    )
    other_board, _ = normalize_record(
        board("greenhouse", "other"), raw, NOW, SourceState.DEMO, 1000
    )
    assert len({job.identity, same_internal.identity, other_board.identity}) == 3


@pytest.mark.parametrize("value", ["2026-11-25T00:00:00", "invalid", "2026-11-25"])
def test_invalid_optional_greenhouse_timestamp(board, value):
    job, notes = normalize_record(
        board("greenhouse"), greenhouse(updated_at=value), NOW, SourceState.DEMO, 100
    )
    assert job.updated_at is None and notes == ("INVALID_UPDATE_TIMESTAMP",)
    assert job.description_quality == "missing"


def test_html_safety_and_technical_tokens():
    html = (
        "<h2>Zorunlu Beceriler</h2><p>I\u0307stanbul</p><ul><li>C, C++, C#, .NET</li>"
        "<li>Node.js, React, React Native</li></ul><script>hidden</script><style>private</style>"
        "<img src='https://outside.invalid'><p>A &amp; B\u202e</p>"
    )
    text, partial = sanitize(html)
    assert (
        text
        == "Zorunlu Beceriler\nİstanbul\n- C, C++, C#, .NET\n- Node.js, React, React Native\nA & B"
    )
    assert not partial
    value, partial = sanitize("x" * (INPUT_LIMIT + 1))
    assert len(value) == INPUT_LIMIT and partial


@pytest.mark.parametrize(
    "raw",
    [
        lever(descriptionPlain="text " * 100),
        lever(descriptionBodyPlain="text " * 100),
        lever(opening="<p>Partial opening</p>"),
        lever(lists=[{"text": "Requirements", "content": "<li>Python</li>"}]),
    ],
)
def test_description_partial(board, raw):
    job, _ = normalize_record(board(), raw, NOW, SourceState.DEMO, 40)
    assert job.description and len(job.description) <= 40 and job.description_quality == "snippet"


def test_lever_pagination_and_counts(fetch):
    pages = {0: [lever("a"), lever("b")], 2: [lever("b"), lever("c")], 4: [lever("d")]}

    def handler(req):
        assert req.url.params["limit"] == "2"
        return httpx.Response(200, json=pages[int(req.url.params["skip"])])

    (row,) = fetch(handler, page_size=2).boards
    assert row.complete and row.stats.pages == 3 and row.stats.raw_records == 5
    assert row.stats.normalized == 5 and row.stats.duplicates == 1 and len(row.jobs) == 4
    assert not row.status.is_live_response and row.retrieved_at is not None
    assert all(job.source_state == "demo" for job in row.jobs)


@pytest.mark.parametrize(
    "last,outcome,pages",
    [
        ([], Outcome.COMPLETE, 2),
        ([lever("a")], Outcome.REPEATED_PAGE, 2),
        (403, Outcome.FORBIDDEN, 1),
        ([{}], Outcome.PAGE_LIMIT, 2),
    ],
)
def test_lever_end_conditions(fetch, last, outcome, pages):
    def handler(req):
        if req.url.params["skip"] == "0":
            return httpx.Response(200, json=[lever("a")])
        return httpx.Response(last) if isinstance(last, int) else httpx.Response(200, json=last)

    (row,) = fetch(handler, page_size=1, max_pages=2).boards
    assert row.outcome == outcome and row.stats.pages == pages and len(row.jobs) == 1
    assert row.status.status == ("success" if row.complete else "partial_success")


@pytest.mark.parametrize(
    "shape,outcome",
    [
        ({"jobs": []}, Outcome.EMPTY),
        ({"jobs": {}}, Outcome.INVALID_RESPONSE),
        ({"jobs": [{}]}, Outcome.INVALID_RECORDS),
        ({"jobs": [greenhouse(), {}]}, Outcome.INVALID_RECORDS),
        ({"jobs": [greenhouse()], "meta": {"total": 2}}, Outcome.RECORD_LIMIT),
        ({"jobs": [greenhouse()], "meta": {"total": 0}}, Outcome.INVALID_RESPONSE),
    ],
)
def test_greenhouse_shape(fetch, board, shape, outcome):
    def handler(request):
        assert dict(request.url.params) == {"content": "true"}
        return httpx.Response(200, json=shape)

    (row,) = fetch(handler, boards=[board("greenhouse")]).boards
    assert row.outcome == outcome and row.stats.attempts == 1


@pytest.mark.parametrize("failed", ["lever", "greenhouse", "both", "none", "empty"])
def test_two_boards_keep_independent_statuses(fetch, board, failed):
    def handler(request):
        provider = "lever" if "lever" in request.url.host else "greenhouse"
        if failed in (provider, "both"):
            return httpx.Response(403)
        if provider == "lever":
            return httpx.Response(200, json=[] if failed == "empty" else [lever()])
        return httpx.Response(200, json={"jobs": [greenhouse()]})

    result = fetch(handler, boards=[board(), board("greenhouse")])
    assert len(result.jobs) == {"both": 0, "none": 2}.get(failed, 1)
    assert [row.board.id for row in result.boards] == ["lever", "greenhouse"]


def test_shared_record_budget(fetch, board):
    def response(_):
        return httpx.Response(200, json={"jobs": [greenhouse(), greenhouse(2), greenhouse(3)]})

    boards = [board("greenhouse"), board("greenhouse", "next")]
    first, second = fetch(response, boards=boards, max_records=2).boards
    assert first.outcome == second.outcome == Outcome.RECORD_LIMIT
    assert (first.stats.raw_records, first.stats.processed_records, second.stats.attempts) == (
        3,
        2,
        0,
    )


@pytest.mark.parametrize(
    "fields,filters,expected",
    [
        ({"city": "İstanbul"}, {"city": "istanbul"}, FilterOutcome.MATCH),
        ({"city": "İzmir"}, {"city": "istanbul"}, FilterOutcome.REJECTED),
        ({"country": "TR"}, {"country": "Türkiye"}, FilterOutcome.MATCH),
        ({}, {"country": "TR"}, FilterOutcome.UNVERIFIABLE),
        ({"work_mode": "remote"}, {"remote_only": True}, FilterOutcome.MATCH),
        ({"work_mode": "onsite"}, {"remote_only": True}, FilterOutcome.REJECTED),
        ({}, {"remote_only": True}, FilterOutcome.UNVERIFIABLE),
        (
            {"employment_type": "internship"},
            {"employment_types": ["internship"]},
            FilterOutcome.MATCH,
        ),
        ({}, {"employment_types": ["internship"]}, FilterOutcome.UNVERIFIABLE),
        ({"updated_at": NOW}, {"max_age_days": 2}, FilterOutcome.UNVERIFIABLE),
        ({"posted_at": NOW}, {"max_age_days": 2}, FilterOutcome.MATCH),
        (
            {},
            {"keywords": ["Python"], "target_roles": ["Backend Geliştirici"]},
            FilterOutcome.MATCH,
        ),
    ],
)
def test_filter_outcomes(board, fields, filters, expected):
    original, _ = normalize_record(board(), lever(), NOW, SourceState.DEMO, 100)
    job = CanonicalJob.model_validate(original.model_dump() | fields)
    assert filter_job(job, SearchFilters(**filters), NOW) == expected


def test_service_reports_filter_exclusions_and_skips_unselected_provider(fetch, board):
    def handler(request):
        assert request.url.host == "api.lever.co"
        values = [
            lever("a", workplaceType="remote"),
            lever("b", workplaceType="remote"),
            lever("c", workplaceType="on-site"),
            lever("d"),
        ]
        return httpx.Response(200, json=values)

    result = fetch(
        handler,
        boards=[board(), board("greenhouse")],
        filters=SearchFilters(providers=["lever"], remote_only=True, max_results=1),
    )
    assert len(result.jobs) == 1
    assert (result.rejected, result.unverifiable, result.result_limit_exclusions) == (1, 1, 1)
    assert result.boards[1].outcome == Outcome.PROVIDER_FILTERED
    assert result.boards[1].stats.attempts == 0


def test_deduplication_requires_identity_or_same_url_company_location(board):
    raw = lever()
    jobs = [
        normalize_record(board(), r, NOW, SourceState.DEMO, 100)[0]
        for r in (raw, raw | {"descriptionPlain": "Complete description"}, lever("independent"))
    ]
    other = [
        CanonicalJob.model_validate(jobs[0].model_dump() | changes)
        for changes in (
            {"source": "greenhouse", "external_id": "other"},
            {"source": "greenhouse", "external_id": "different-company", "company": "Other"},
            {
                "source": "greenhouse",
                "external_id": "different-location",
                "location_text": "Toronto",
            },
        )
    ]
    chosen, count = deduplicate([*jobs, *other])
    assert count == 2 and len(chosen) == 4
    assert any(job.description == "Complete description" for job in chosen)
    assert deduplicate([*reversed(jobs), *other]) == (chosen, count)
