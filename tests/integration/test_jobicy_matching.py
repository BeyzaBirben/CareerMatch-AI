import asyncio
from datetime import UTC, datetime
from urllib.parse import unquote

import httpx
import pytest

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker, HybridRankingConfig
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.planning import QueryPlanner, SearchPreferences
from careermatch.providers import BoardCatalog, JobDiscoveryService, ProviderRegistry
from careermatch.providers.jobicy.config import TURKEY_TECH, JobicyConfig
from careermatch.schemas import SearchFilters
from careermatch.skills import enrich_candidate_skills

pytestmark = pytest.mark.usefixtures("offline_provider_http")
NOW = datetime(2026, 11, 25, tzinfo=UTC)


def job(identifier, text, **details):
    return {
        "id": identifier,
        "url": f"https://jobicy.com/jobs/{identifier}-test",
        "jobTitle": "Backend Developer",
        "companyName": "Synthetic Company",
        "jobGeo": "Türkiye",
        "jobType": ["Full-Time"],
        "jobDescription": text,
    } | details


@pytest.mark.parametrize("language,failed", [("en", False), ("tr", True)])
def test_strict_jobicy_to_hybrid_pipeline(
    language, failed, pdf_factory, docx_factory, semantic_backend
):
    private = "SYNTHETIC_PRIVATE person@example.invalid +90 555 010 1234"
    cv = (
        "I used Python and FastAPI to build services. I used PostgreSQL, Docker and Git."
        if language == "en"
        else "Python ve FastAPI ile servisler geliştirdim. PostgreSQL, Docker ve Git kullandım."
    )
    kind = "pdf" if language == "en" else "docx"
    body = (
        pdf_factory(pages=(private, cv))
        if kind == "pdf"
        else docx_factory(paragraphs=(private, cv))
    )
    candidate = enrich_candidate_skills(
        create_candidate_profile(parse_resume(body, "synthetic." + kind))
    )
    preferences = SearchPreferences(
        selected_roles=["Backend Developer"],
        accepted_detected_skills=["Python", "FastAPI"],
        query_language=language,
    )
    plan = QueryPlanner().plan(
        candidate,
        SearchPreferences(
            **preferences.model_dump(exclude={"filters"}),
            filters=SearchFilters(country="Türkiye", remote_only=True, max_results=15),
        ),
    )
    assert plan.status == "ready"
    wanted = job(
        1,
        "<h2>Requirements</h2><ul><li><p>Python.</p></li><li><p>Kubernetes.</p></li></ul>"
        "<h3>Preferred Qualifications</h3><ul><li><p>Terraform.</p></li></ul>",
    )
    closed = job(2, "<h2>Requirements</h2><li>Python</li>")
    foreign = job(3, "Python FastAPI PostgreSQL Docker Git\nLocation: US only", jobGeo="Anywhere")
    incomplete = job(4, "", jobExcerpt="Remote API engineering")
    unknown = job(5, "Python and Docker", jobGeo="Anywhere")
    uncertain = job(6, "Python in Europe", jobGeo="Europe")
    recorded = []

    def handler(request):
        recorded.append(request)
        outbound = unquote(str(request.url)) + " ".join(request.headers.values())
        assert request.method == "GET" and request.content == b""
        assert not set(request.headers) & {"authorization", "cookie"}
        assert not set(request.url.params) & {"tag", "embedding"}
        for marker in (
            "SYNTHETIC_PRIVATE",
            "person@example.invalid",
            "555 010",
            str(candidate.profile_id),
            cv,
            "Python",
            "FastAPI",
            "Backend Developer",
            "remote_only",
        ):
            assert marker not in outbound
        params = dict(request.url.params)
        if request.url.path == "/api/jobs/status":
            ids = list(map(int, params["ids"].split(",")))
            assert set(ids) == {1, 2, 4, 5}
            return httpx.Response(
                200,
                json=dict(
                    apiVersion="2.2.22",
                    checkedAt=NOW.isoformat(),
                    count=len(ids),
                    jobs=[
                        {
                            "id": i,
                            "status": {1: "active", 2: "closed", 4: "active", 5: "unknown"}[i],
                        }
                        for i in ids
                    ],
                    statusCode=200,
                    success=True,
                ),
            )
        assert request.url.path == "/api/jobs"
        geo = params["geo"]
        if failed and geo == "emea":
            return httpx.Response(403)
        by_geo = {
            "turkiye": [wanted, closed, foreign, incomplete, unknown, uncertain],
            "anywhere": [wanted, unknown],
            "emea": [wanted, foreign],
        }
        jobs = by_geo[geo]
        params["count"] = int(params["count"])
        return httpx.Response(
            200,
            json=dict(
                apiVersion="2.2.22",
                documentationUrl="https://jobicy.com/jobs-rss-feed",
                jobCount=len(jobs),
                lastUpdate="",
                nextCursor=None,
                hasMore=False,
                appliedFilters=params,
                jobs=jobs,
                statusCode=200,
                success=True,
            ),
        )

    tick = [0.0]

    async def sleeper(delay):
        tick[0] += delay

    service = JobDiscoveryService(
        ProviderRegistry(BoardCatalog(boards=[])),
        transport=httpx.MockTransport(handler),
        clock=lambda: tick[0],
        sleeper=sleeper,
        now=lambda: NOW,
    )
    result = asyncio.run(
        service.fetch_jobicy(TURKEY_TECH, JobicyConfig(), plan=plan, check_count=10)
    )
    assert result.attempts == len(recorded) == 4
    assert result.duplicates == (2 if failed else 4)
    assert len(result.listings) == 6 and result.rejected == result.unverifiable == 1
    assert all(row.job.source_state == "demo" for row in result.listings)
    assert result.queries[-1].outcome == ("forbidden" if failed else "complete")
    assert {row.job.external_id for row in result.active_listings} == {"1", "4"}
    assert any(entry.status == "unknown" and entry.id == 5 for entry in result.availability.entries)
    corpus, _, _ = load_evaluation_fixtures()
    ranker = HybridRanker(
        TfidfBaseline().fit(corpus),
        SemanticEncoder(backend=semantic_backend),
        HybridRankingConfig(language=language),
    )
    index = ranker.build_index(tuple(row.job for row in result.active_listings))
    matches = ranker.rank(candidate, index, preferences=preferences)
    full = next(row for row in matches if row.job.external_id == "1")
    assert len(matches) == 2 and full.skills.matched_required == ("Python",)
    assert full.skills.missing_required == ("Kubernetes",) and full.components.experience is None
    assert full.skills.missing_preferred == ("Terraform",)
    assert full.evidence_assessment.absolute_suitability == "undetermined"
    assert full.to_ranked_job().job.url.host == "jobicy.com"
    assert any("SNIPPET_JOB" in row.reason_codes for row in matches)
    assert all("SYNTHETIC_PRIVATE" not in row.model_dump_json() for row in matches)
