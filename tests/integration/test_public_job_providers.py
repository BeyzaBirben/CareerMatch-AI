import asyncio
from urllib.parse import unquote

import httpx
import pytest

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker, HybridRankingConfig
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.planning import QueryPlanner, SearchPreferences
from careermatch.providers import (
    Board,
    BoardCatalog,
    FetchLimits,
    JobDiscoveryService,
    ProviderRegistry,
)
from careermatch.schemas import SearchFilters
from careermatch.skills import enrich_candidate_skills

pytestmark = pytest.mark.usefixtures("offline_provider_http")


@pytest.mark.parametrize("scenario", ["lever", "greenhouse", "both", "partial"])
def test_provider_to_hybrid(scenario, docx_factory, pdf_factory, semantic_backend):
    english = scenario in ("lever", "partial")
    private = "SYNTHETIC_PRIVATE person@example.invalid +90 555 010 1234"
    cv = (
        "I built Python and FastAPI applications. PostgreSQL and Docker."
        if english
        else "Python ve FastAPI ile servis geliştirdim. PostgreSQL ve Docker kullandım."
    )
    filename = "synthetic.pdf" if english else "synthetic.docx"
    document = (
        pdf_factory(pages=(private, cv)) if english else docx_factory(paragraphs=(private, cv))
    )
    candidate = enrich_candidate_skills(create_candidate_profile(parse_resume(document, filename)))
    preferences = SearchPreferences(
        selected_roles=["Backend Developer" if english else "Backend Geliştirici"],
        query_language="en" if english else "tr",
        accepted_detected_skills=["Python"],
        filters=SearchFilters(keywords=["FastAPI"]),
        approve_keywords=True,
    )
    plan = QueryPlanner().plan(candidate, preferences)
    assert plan.filters.keywords == ("FastAPI",) and plan.status == "ready"

    provider_names = ("lever", "greenhouse") if scenario in ("both", "partial") else (scenario,)
    boards = [
        Board(
            id=name,
            company="Synthetic Employer",
            provider=name,
            slug="fictional",
            instance="global" if name == "lever" else None,
            careers_url="https://example.invalid/careers",
            enabled=True,
            verification="verified",
            reviewed_on="2026-11-25",
            references=["https://example.invalid/approved"],
            retrieval_permission="approved",
            processing_permission="approved",
        )
        for name in provider_names
    ]
    shared_url = "https://example.invalid/jobs/1"
    requests = []

    def handler(request):
        requests.append(request)
        assert request.method == "GET" and request.content == b""
        assert "authorization" not in request.headers and "cookie" not in request.headers
        assert request.url.path in ("/v0/postings/fictional", "/v1/boards/fictional/jobs")
        outgoing = unquote(str(request.url)) + " ".join(request.headers.values())
        for marker in (
            "SYNTHETIC_PRIVATE",
            "person@example.invalid",
            "555 010",
            str(candidate.profile_id),
            "Python",
            "FastAPI",
            "PostgreSQL",
            "Docker",
            "Backend",
            "embedding",
            cv,
        ):
            assert marker not in outgoing
        if request.url.host == "api.lever.co":
            assert dict(request.url.params) == {"mode": "json", "skip": "0", "limit": "50"}
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "one",
                        "text": "Backend Developer",
                        "hostedUrl": shared_url,
                        "descriptionPlain": "Build backend service APIs",
                        "lists": [
                            {"text": "Requirements", "content": "<li>Python</li><li>FastAPI</li>"}
                        ],
                    },
                    {
                        "id": "two",
                        "text": "Backend Developer",
                        "hostedUrl": "https://example.invalid/jobs/2",
                    },
                ],
            )
        assert dict(request.url.params) == {"content": "true"}
        if scenario == "partial":
            return httpx.Response(403)
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 42,
                        "title": "Backend Geliştirici",
                        "absolute_url": shared_url,
                        "content": "&lt;h2&gt;Aranan Nitelikler&lt;/h2&gt;&lt;ul&gt;"
                        "&lt;li&gt;Python&lt;/li&gt;&lt;li&gt;FastAPI&lt;/li&gt;&lt;/ul&gt;",
                    },
                    {
                        "id": 43,
                        "title": "Backend Geliştirici",
                        "absolute_url": "https://example.invalid/jobs/3",
                        "content": "<p>" + ("Backend services. " * 100) + "</p>",
                    },
                ]
            },
        )

    service = JobDiscoveryService(
        ProviderRegistry(BoardCatalog(boards=boards)),
        transport=httpx.MockTransport(handler),
        limits=FetchLimits(max_description_chars=256),
    )
    result = asyncio.run(service.fetch_boards(list(provider_names), plan=plan))
    assert len(requests) == len(provider_names)
    assert result.filters == plan.filters
    assert all(j.source_state == "demo" for j in result.jobs)
    assert result.duplicates == (1 if scenario == "both" else 0)
    if scenario == "partial":
        assert [row.outcome for row in result.boards] == ["complete", "forbidden"]
    if scenario in ("both", "greenhouse"):
        gh = next(r for r in result.boards if r.board.provider == "greenhouse")
        assert "Aranan Nitelikler\n- Python\n- FastAPI" in gh.jobs[0].description

    corpus, _, _ = load_evaluation_fixtures()
    ranker = HybridRanker(
        TfidfBaseline().fit(corpus),
        SemanticEncoder(backend=semantic_backend),
        HybridRankingConfig(language="en" if english else "tr"),
    )
    matches = ranker.rank(candidate, ranker.build_index(result.jobs), preferences=preferences)
    assert len(matches) == len(result.jobs)
    full = next(r for r in matches if r.job.url.path == "/jobs/1")
    assert set(full.skills.matched_required) == {"Python", "FastAPI"}
    assert full.evidence_assessment.absolute_suitability == "undetermined"
    assert full.evidence_assessment.positively_supported == ("required_skills",)
    assert full.to_ranked_job().job.url.path == "/jobs/1"
    for match in matches:
        assert "SYNTHETIC_PRIVATE" not in match.model_dump_json()
        assert match.evidence_assessment.description_quality == match.job.description_quality
    if scenario in ("lever", "partial", "both"):
        assert any("TITLE_ONLY_JOB" in row.reason_codes for row in matches)
    if scenario in ("greenhouse", "both"):
        assert any("SNIPPET_JOB" in row.reason_codes for row in matches)
