from dataclasses import replace
from datetime import UTC, datetime

import pytest

from careermatch.matching.embeddings.exceptions import EmbeddingError
from careermatch.matching.hybrid import HybridRankingConfig
from careermatch.matching.hybrid.ranking import eligible
from careermatch.planning import SearchPreferences
from careermatch.schemas import SearchFilters


@pytest.mark.parametrize(
    "field,expected,kwargs",
    [
        ("country", "TR", {"country": "tr"}),
        ("city", "İzmir", {"city": "İzmir"}),
        ("work_mode", "remote", {"remote_only": True}),
        ("employment_type", "full_time", {"employment_types": ["full_time"]}),
    ],
)
def test_hard_filters_unknown_and_known(job, field, expected, kwargs):
    now = datetime.now(UTC)
    assert not eligible(job(), SearchFilters(**kwargs), now)
    assert eligible(job(**{field: expected}), SearchFilters(**kwargs), now)


def test_pool_before_fusion_sort_top_k(ranker, job, candidate):
    jobs = [
        job("Python services", key="z", work_mode="remote"),
        job("Python services", key="a", work_mode="remote"),
        job("React web", key="c", work_mode="onsite"),
    ]
    index = ranker.build_index(jobs)
    prefs = SearchPreferences(filters=SearchFilters(remote_only=True))
    rows = ranker.rank(candidate(), index, preferences=prefs, top_k=1)
    assert len(rows) == 1 and rows[0].job.external_id == "a"
    assert rows[0].final_score is None and "UNSCORABLE" in rows[0].reason_codes
    with pytest.raises(ValueError):
        rows[0].to_ranked_job()
    assert ranker.rank(candidate(), ranker.build_index([])) == ()
    with pytest.raises(ValueError):
        ranker.rank(candidate(), index, top_k=0)


def test_incompatible_pool_and_failure_propagation(ranker, job, candidate, semantic_backend):
    jobs = [job("Python backend"), job("CSS styles", key="two")]
    first = ranker.build_index(jobs)
    other = ranker.build_index([job("Different text"), jobs[1]])
    with pytest.raises(ValueError):
        ranker.rank(candidate(), replace(first, semantic=other.semantic))
    with pytest.raises(Exception, match="(?i)duplicate"):
        ranker.build_index([jobs[0], jobs[0]])
    semantic_backend.mode = "nan"
    with pytest.raises(EmbeddingError):
        ranker.rank(candidate(), first)


@pytest.mark.parametrize(
    "lang,gap,preferred,unknown",
    [
        ("en", "Required, no evidence", "Preferred, no evidence", "Experience could not"),
        ("tr", "Zorunlu, profilde kanıt yok", "Tercih edilen, profilde kanıt yok", "Deneyim uyumu"),
    ],
)
def test_explanation_matches_evidence(ranker, job, candidate, lang, gap, preferred, unknown):
    ranker.config = HybridRankingConfig(language=lang)
    jobs = [job(required_skills=["Python", "Kubernetes"], preferred_skills=["Rust"])]
    (result,) = ranker.rank(
        candidate("PRIVATE_ALIAS", confirmed_skills=["Python"]), ranker.build_index(jobs)
    )
    for word in (gap, preferred, unknown, "Kubernetes", "Rust", "Python"):
        assert word in result.explanation
    assert result.quality.available_weight == 0.35 and result.components.experience is None
    assert "TITLE_ONLY_JOB" in result.reason_codes
    assert all(
        term not in result.explanation.lower() for term in ("hiring", "işe alın", "private_alias")
    )
    converted = result.to_ranked_job()
    assert converted.semantic_score == result.retrieval.normalized_semantic
    assert converted.matched_skills == ("Python",)
    assert set(converted.missing_skills) == {"Kubernetes", "Rust"}


def test_structured_signals_ignore_personal_identifiers(ranker, job, candidate):
    index = ranker.build_index(
        [
            job(required_skills=["Python"], years_required=2),
            job("React interfaces", key="b", required_skills=["JavaScript"]),
        ]
    )
    versions = [
        candidate(name + "\nI used Python.", years_experience=3, education_summary=school)
        for name, school in [("Alex Example", "School A"), ("Deniz Example", "School B")]
    ]
    rows = [ranker.rank(profile, index) for profile in versions]
    for batch in rows:
        assert {r.job.external_id for r in batch} == {"one", "b"}
    grouped = [
        {r.job_identity: (r.skills, r.components.experience, r.components.role) for r in batch}
        for batch in rows
    ]
    assert grouped[0] == grouped[1]


def test_prepared_task06_preferences_and_wrong_owner(ranker, candidate, job):
    from careermatch.planning import prepare_search_profile

    profile = candidate(confirmed_skills=["Python"])
    plan = prepare_search_profile(profile, SearchPreferences(selected_roles=["Backend Engineer"]))
    index = ranker.build_index([job(required_skills=["Python"])])
    (row,) = ranker.rank(profile, index, preferences=plan)
    assert row.components.role == 1 and row.skills.matched_required == ("Python",)
    with pytest.raises(ValueError, match="Incompatible"):
        ranker.rank(candidate(), index, preferences=plan)


def test_filter_by_age_safe_for_unknown_and_large_limit(job):
    now = datetime(2026, 11, 24, tzinfo=UTC)
    recent = SearchFilters(max_age_days=1)
    assert not eligible(job(), recent, now)
    assert not eligible(job(posted_at="2026-11-22T00:00:00Z"), recent, now)
    assert eligible(job(posted_at="2026-11-23T00:00:00Z"), recent, now)
    assert eligible(job(posted_at=now), SearchFilters(max_age_days=10**12), now)


def test_explicit_neutral_policy_is_visible(ranker, candidate, job):
    ranker.config = HybridRankingConfig(missing_policy="neutral_half")
    (row,) = ranker.rank(candidate(), ranker.build_index([job(required_skills=["Python"])]))
    assert "MISSING_NEUTRAL_IMPUTATION" in row.reason_codes
    assert "neutral" in row.explanation
    assert row.components.role is None and row.quality.effective_weights.role == 0.05
