import json

import pytest

from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.planning import (
    PlanStatus,
    QueryPlanner,
    SearchPreferences,
    approve_roles,
    plan_candidate_search,
)
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.skills import SkillExtractor, enrich_candidate_skills

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.fixture(scope="module")
def planner():
    return QueryPlanner()


@pytest.mark.parametrize("kind", ["pdf", "docx"])
@pytest.mark.parametrize(
    ("language", "text", "title"),
    [
        (
            "en",
            "I developed backend services using Python, FastAPI, PostgreSQL and Docker.",
            "Backend Developer",
        ),
        (
            "tr",
            "Python, FastAPI, PostgreSQL ve Docker kullanarak backend servisleri geliştirdim.",
            "Backend Geliştirici",
        ),
    ],
)
def test_resume_to_approved_search_flow(
    kind, language, text, title, pdf_factory, docx_factory, planner, monkeypatch
):
    private = "SYNTHETIC_PRIVATE_SENTINEL synthetic@example.invalid +90 555 000 0000"
    content = (
        pdf_factory(pages=(private + "\n" + text,))
        if kind == "pdf"
        else (docx_factory(paragraphs=(private, text)))
    )
    parsed = parse_resume(content, "synthetic." + kind)
    candidate = create_candidate_profile(parsed)
    enriched = enrich_candidate_skills(candidate)
    assert {"Python", "FastAPI", "PostgreSQL", "Docker"} <= set(enriched.detected_skills)
    assert enriched.confirmed_skills == ()

    def forbidden(*args, **kwargs):
        raise AssertionError("Enriched profiles must be reused without extraction.")

    monkeypatch.setattr(SkillExtractor, "extract", forbidden)
    preferences = SearchPreferences(
        query_language=language,
        accepted_detected_skills=["Python", "FastAPI"],
        filters=SearchFilters(country="Türkiye", remote_only=True, max_results=12),
    )
    profile = planner.prepare(enriched, preferences)
    assert profile.profile_id == enriched.profile_id
    assert profile.years_experience is None
    assert planner.build(profile).status == PlanStatus.NEEDS_ROLE_SELECTION
    assert "backend_developer" in {suggestion.role_id for suggestion in profile.suggested_roles}
    approved = approve_roles(
        profile, [title], role_catalog=planner.role_catalog, taxonomy=planner.taxonomy
    )
    plan = planner.build(approved)
    assert plan.status == PlanStatus.READY
    assert any(query.phrase == title for query in plan.queries)
    assert plan.filters.country == "Türkiye"
    assert plan.filters.remote_only is True
    assert plan.filters.max_results == 12
    assert (
        plan_candidate_search(
            enriched, SearchPreferences(selected_roles=[title]), planner=planner
        ).status
        == PlanStatus.READY
    )
    serialized = plan.model_dump_json() + json.dumps(plan.to_discovery_payload())
    for value in [
        "SYNTHETIC_PRIVATE_SENTINEL",
        "synthetic@example.invalid",
        "+90 555",
        str(enriched.profile_id),
        enriched.clean_text,
    ]:
        assert value not in serialized


@pytest.mark.parametrize("kind", ["pdf", "docx"])
def test_incomplete_and_conflicting_profiles(kind, pdf_factory, docx_factory, planner):
    text = "Education\nFictional interdisciplinary studies"
    content = pdf_factory(pages=(text,)) if kind == "pdf" else docx_factory(paragraphs=(text,))
    candidate = enrich_candidate_skills(
        create_candidate_profile(parse_resume(content, "cv." + kind))
    )
    assert planner.plan(candidate).status == PlanStatus.INSUFFICIENT_INFORMATION
    assert (
        planner.plan(
            candidate,
            {
                "filters": {
                    "remote_only": True,
                    "work_modes": ["onsite"],
                }
            },
        ).status
        == PlanStatus.INVALID_PREFERENCES
    )


def test_wrapper_reextracts_only_with_explicit_request(planner):
    candidate = CandidateProfile(
        source_file_type="pdf", clean_text="Technical Skills\nPython, FastAPI, Docker"
    )
    assert planner.plan(candidate).status == PlanStatus.INSUFFICIENT_INFORMATION
    refreshed = plan_candidate_search(candidate, refresh_skills=True, planner=planner)
    assert refreshed.status == PlanStatus.NEEDS_ROLE_SELECTION
    assert refreshed.suggested_roles
    assert candidate.detected_skills == ()


def test_planning_performs_no_file_writes(tmp_path, monkeypatch, planner, caplog, capsys):
    candidate = CandidateProfile(
        source_file_type="pdf",
        clean_text="PRIVATE_SENTINEL",
        confirmed_skills=["Python"],
        target_roles=["Python Developer"],
    )
    monkeypatch.chdir(tmp_path)
    plan = planner.plan(candidate)
    assert plan.status == PlanStatus.READY
    assert not list(tmp_path.iterdir())
    assert "PRIVATE_SENTINEL" not in caplog.text
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""
