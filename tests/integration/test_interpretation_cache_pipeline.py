import asyncio
import json
from datetime import UTC, datetime, timedelta

import pytest

from careermatch.matching.hybrid.interpretation_cache import JobInterpretationCache
from careermatch.planning import SearchPreferences
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.services import (
    ModelResources,
    RecommendationConfig,
    RecommendationOptions,
    RecommendationService,
)
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.ui.diagnostics import skill_gaps
from scripts.benchmark_storage import SyntheticBackend, listing

NOW = datetime(2026, 12, 15, tzinfo=UTC)
pytestmark = pytest.mark.usefixtures("offline_provider_http")


def seed(repo: JobRepository, now: datetime) -> None:
    specs = (
        (
            1,
            "Backend Developer",
            "Requirements:\n- Python and FastAPI.\n- SQL or PostgreSQL.\n"
            "Minimum 3 years of experience.",
        ),
        (
            2,
            "Senior Machine Learning Engineer",
            "Gereksinimler:\n- Python ve PyTorch.\n- Tercihen Docker.\nEn az 2 yıl deneyim.",
        ),
        (
            3,
            "Junior Mobile Developer",
            "Requirements: Kotlin or Swift.\nNo prior experience required.",
        ),
        (
            4,
            "Data Analyst",
            "About us: Our team uses SQL and Python internally. Responsibilities: weekly KPIs.",
        ),
        (
            5,
            "DevOps Engineer",
            "Required:\n- Docker and Kubernetes.\n5 years software experience, 2 years AWS.",
        ),
    )
    rows = []
    for idx, title, desc in specs:
        item = listing(idx, now, desc)
        rows.append(
            item.model_copy(
                update={"job": item.job.model_copy(update={"title": title})}
            )
        )
    repo.upsert(rows)
    repo.observe([StatusEntry(id=idx, status="active", checked_at=now) for idx, _, _ in specs])


def build_candidate(
    skills: tuple[str, ...],
    roles: tuple[str, ...],
    years: float | None,
    language: str = "en",
):
    profile = CandidateProfile(
        source_file_type="pdf",
        clean_text="Synthetic candidate profile covering " + ", ".join(skills),
        detected_skills=skills,
        confirmed_skills=skills,
        target_roles=roles,
        years_experience=years,
        language=language,
    )
    prefs = SearchPreferences(
        selected_roles=roles,
        accepted_detected_skills=skills,
        query_language=language,
        filters=SearchFilters(remote_only=False, providers=("jobicy",), max_results=10),
    )
    return profile, prefs


def make_service(
    tmp_path, *, name: str = "cache.sqlite3", profile: str = "legacy", shared_cache=None
):
    clock = [NOW]
    repo = JobRepository(
        Database(StorageConfig(path=tmp_path / name, mode="demo")),
        now=lambda: clock[0],
    )
    service = RecommendationService(
        repo,
        resources=ModelResources(
            repo,
            demo_backend=SyntheticBackend(),
            profile=profile,
            interpretation_cache=shared_cache,
        ),
    )
    service.initialize_storage()
    seed(repo, clock[0])
    return service, repo, clock


@pytest.mark.parametrize(
    "policy", ["legacy", "coverage_adjusted", "evidence_aware", "evidence_grouped"]
)
@pytest.mark.parametrize("language", ["en", "tr"])
@pytest.mark.parametrize("years", [None, 0.0, 2.0])
def test_cached_and_uncached_equivalence_across_policies_languages_and_experience(
    tmp_path, policy, language, years
):
    profile, prefs = build_candidate(
        ("Python", "FastAPI", "SQL"), ("Backend Developer",), years, language
    )
    options = RecommendationOptions(
        mode="local",
        language=language,
        years_experience=years,
        ordering_policy=policy,
    )
    service, _, _ = make_service(tmp_path)
    try:
        uncached_view = service.recommend(profile, prefs, options)
        service.resources.reset()
        service.recommend(profile, prefs, options)
        cached_second = service.recommend(profile, prefs, options)
        assert cached_second.interpretation_cache.hits == 5
        assert cached_second.interpretation_cache.misses == 0
        assert cached_second.interpretation_cache.interpreter_calls == 0
        assert [i.model_dump(mode="json") for i in uncached_view.recommendations] == [
            i.model_dump(mode="json") for i in cached_second.recommendations
        ]
        assert skill_gaps(uncached_view.recommendations) == skill_gaps(
            cached_second.recommendations
        )
    finally:
        service.close()


def test_multi_candidate_isolation_concurrent_and_language_sharing(tmp_path):
    service, _, _ = make_service(tmp_path, name="multi.sqlite3")
    c_backend = build_candidate(("Python", "FastAPI", "SQL"), ("Backend Developer",), 4.0, "en")
    c_ml = build_candidate(("Python", "PyTorch"), ("Machine Learning Engineer",), 1.0, "tr")
    c_zero = build_candidate(("Kotlin", "Git"), ("Mobile Developer",), 0.0, "en")
    c_unknown = build_candidate(("Docker", "Kubernetes"), ("DevOps Engineer",), None, "tr")
    batch = (
        (*c_backend, RecommendationOptions(mode="local", language="en", years_experience=4.0)),
        (*c_ml, RecommendationOptions(mode="local", language="tr", years_experience=1.0)),
        (*c_zero, RecommendationOptions(mode="local", language="en", years_experience=0.0)),
        (*c_unknown, RecommendationOptions(mode="local", language="tr", years_experience=None)),
    )
    try:
        sequential = [service.recommend(p, pr, opt) for p, pr, opt in batch]
        assert sequential[0].interpretation_cache.misses == 5
        for follow in sequential[1:]:
            assert follow.interpretation_cache.hits == 5
            assert follow.interpretation_cache.misses == 0
            assert follow.interpretation_cache.interpreter_calls == 0
        assert (
            sequential[0].recommendations[0].identity != sequential[2].recommendations[0].identity
        )
        assert sequential[1].recommendations[0].requirements.minimum_years == 2.0
        assert sequential[1].recommendations[0].components.experience == 0.5
        assert sequential[3].recommendations[0].components.experience is None

        async def run_all():
            return await asyncio.gather(
                *(service.recommend_async(p, pr, opt) for p, pr, opt in batch)
            )

        concurrent = asyncio.run(run_all())
        for seq, conc in zip(sequential, concurrent, strict=True):
            assert [i.model_dump(mode="json") for i in seq.recommendations] == [
                i.model_dump(mode="json") for i in conc.recommendations
            ]
    finally:
        service.close()


def test_freshness_closed_deleted_edited_and_revoked_safety(tmp_path):
    service, repo, clock = make_service(tmp_path, name="safety.sqlite3")
    profile, prefs = build_candidate(("Python", "SQL", "FastAPI"), ("Backend Developer",), 3.0)
    opts = RecommendationOptions(mode="local", language="en", years_experience=3.0)
    try:
        warm = service.recommend(profile, prefs, opts)
        assert warm.interpretation_cache.misses == 5

        clock[0] = NOW + timedelta(minutes=5)
        updated = listing(1, clock[0], "Requirements:\n- Go and Rust.\nMinimum 6 years experience.")
        updated = updated.model_copy(
            update={"job": updated.job.model_copy(update={"title": "Staff Systems Engineer"})}
        )
        repo.upsert([updated])
        repo.observe([StatusEntry(id=1, status="active", checked_at=clock[0])])
        edited = service.recommend(profile, prefs, opts)
        assert edited.interpretation_cache.hits == 4
        assert edited.interpretation_cache.misses == 1
        assert edited.interpretation_cache.interpreter_calls == 1
        edited_job1 = next(i for i in edited.recommendations if i.identity == "jobicy:1")
        assert edited_job1.requirements.minimum_years == 6.0

        clock[0] = clock[0] + timedelta(seconds=1)
        repo.observe([StatusEntry(id=2, status="closed", checked_at=clock[0])])
        closed_res = service.recommend(profile, prefs, opts)
        assert all(i.identity != "jobicy:2" for i in closed_res.recommendations)

        repo.delete_job("jobicy:3")
        deleted_res = service.recommend(profile, prefs, opts)
        assert all(i.identity != "jobicy:3" for i in deleted_res.recommendations)

        clock[0] = NOW + timedelta(days=30)
        expired_res = service.recommend(profile, prefs, opts)
        assert expired_res.status == "no_fresh_active_jobs"
        assert expired_res.recommendations == ()

        clock[0] = NOW + timedelta(minutes=10)
        seed(repo, clock[0])
        re_warm = service.recommend(profile, prefs, opts)
        assert re_warm.status == "success"
        assert service.resources.interpretation_cache.snapshot().entries > 0

        repo.revoke_and_purge("jobicy")
        revoked_res = service.recommend(profile, prefs, opts)
        assert revoked_res.status == "empty_local_pool"
        assert revoked_res.interpretation_cache.invalidations > 0
        assert "permission_revoked" in revoked_res.interpretation_cache.invalidation_reasons
        assert service.resources.interpretation_cache.snapshot().entries == 0
    finally:
        service.close()


def test_profile_isolation_reset_and_pool_budget_boundary(tmp_path):
    shared = JobInterpretationCache()
    s_legacy, _, _ = make_service(
        tmp_path, name="legacy.sqlite3", profile="legacy", shared_cache=shared
    )
    s_exp, _, _ = make_service(
        tmp_path, name="exp.sqlite3", profile="experimental-1.2.0", shared_cache=shared
    )
    profile, prefs = build_candidate(("Python", "SQL", "FastAPI"), ("Backend Developer",), 3.0)
    opts = RecommendationOptions(mode="local", language="en", years_experience=3.0)
    try:
        r_leg = s_legacy.recommend(profile, prefs, opts)
        r_exp = s_exp.recommend(profile, prefs, opts)
        assert r_leg.interpretation_cache.misses == 5
        assert r_exp.interpretation_cache.misses == 5
        assert shared.snapshot().entries == 10

        r_leg_2 = s_legacy.recommend(profile, prefs, opts)
        assert r_leg_2.interpretation_cache.hits == 5

        s_legacy.resources.reset()
        assert shared.snapshot().entries == 0

        limited_repo = s_legacy.repo
        capped = RecommendationService(
            limited_repo,
            config=RecommendationConfig(pool_budget=2, default_top_k=10),
            resources=ModelResources(limited_repo, demo_backend=SyntheticBackend()),
        )
        try:
            res = capped.recommend(profile, prefs, opts)
            assert res.pool.selected == 2 and res.pool.omitted == 3
            assert res.interpretation_cache.misses == 2
        finally:
            capped.close()
    finally:
        s_legacy.close()
        s_exp.close()


@pytest.mark.parametrize("profile_name", ["legacy", "experimental-1.1.0", "experimental-1.2.0"])
@pytest.mark.parametrize(
    "policy", ["legacy", "coverage_adjusted", "evidence_aware", "evidence_grouped"]
)
def test_all_matching_profiles_equivalence_and_shared_isolation(tmp_path, profile_name, policy):
    profile, prefs = build_candidate(
        ("Python", "FastAPI", "SQL", "PostgreSQL"),
        ("Backend Developer",),
        3.0,
        "en",
    )
    options = RecommendationOptions(
        mode="local", language="en", years_experience=3.0, ordering_policy=policy
    )
    uncached, _, _ = make_service(
        tmp_path, name=f"uncached_{profile_name}_{policy}.sqlite3", profile=profile_name
    )
    cached, _, _ = make_service(
        tmp_path, name=f"cached_{profile_name}_{policy}.sqlite3", profile=profile_name
    )
    try:
        uncached.resources.reset()
        ref = uncached.recommend(profile, prefs, options)
        first = cached.recommend(profile, prefs, options)
        warm = cached.recommend(profile, prefs, options)
        assert ref.status == first.status == warm.status == "success"
        assert warm.interpretation_cache.hits == 5
        assert warm.interpretation_cache.misses == 0
        assert warm.interpretation_cache.interpreter_calls == 0
        assert [i.model_dump(mode="json") for i in ref.recommendations] == [
            i.model_dump(mode="json") for i in first.recommendations
        ]
        assert [i.model_dump(mode="json") for i in ref.recommendations] == [
            i.model_dump(mode="json") for i in warm.recommendations
        ]
        assert json.loads(json.dumps(skill_gaps(ref.recommendations))) == json.loads(
            json.dumps(skill_gaps(warm.recommendations))
        )
    finally:
        uncached.close()
        cached.close()


def test_simultaneous_three_profile_cache_isolation(tmp_path):
    shared = JobInterpretationCache()
    svcs = [
        make_service(
            tmp_path, name=f"shared_{idx}.sqlite3", profile=profile_name, shared_cache=shared
        )[0]
        for idx, profile_name in enumerate(("legacy", "experimental-1.1.0", "experimental-1.2.0"))
    ]
    profile, prefs = build_candidate(
        ("Python", "FastAPI", "SQL"), ("Backend Developer",), 3.0, "en"
    )
    opts = RecommendationOptions(mode="local", language="en", years_experience=3.0)
    try:
        for expected_entries, svc in zip((5, 10, 15), svcs, strict=True):
            cold = svc.recommend(profile, prefs, opts)
            warm = svc.recommend(profile, prefs, opts)
            assert cold.interpretation_cache.misses == 5 and cold.interpretation_cache.hits == 0
            assert warm.interpretation_cache.hits == 5 and warm.interpretation_cache.misses == 0
            assert shared.snapshot().entries == expected_entries
    finally:
        for svc in svcs:
            svc.close()


def test_mid_request_revocation_purges_cache_on_storage_error(tmp_path, monkeypatch):
    service, repo, _ = make_service(tmp_path, name="mid_revoke.sqlite3")
    profile, prefs = build_candidate(("Python", "SQL", "FastAPI"), ("Backend Developer",), 3.0)
    opts = RecommendationOptions(mode="local", language="en", years_experience=3.0)
    try:
        warm = service.recommend(profile, prefs, opts)
        assert warm.status == "success"
        assert service.resources.interpretation_cache.snapshot().entries == 5

        original_lookup = service.resources.cache.lookup
        triggered = False

        def revoke_during_lookup(*args, **kwargs):
            nonlocal triggered
            if not triggered:
                triggered = True
                repo.revoke_and_purge("jobicy")
            return original_lookup(*args, **kwargs)

        monkeypatch.setattr(service.resources.cache, "lookup", revoke_during_lookup)
        res = service.recommend(profile, prefs, opts)
        assert res.status == "pool_changed"
        assert res.recommendations == ()
        assert service.resources.interpretation_cache.snapshot().entries == 0
        assert res.interpretation_cache.invalidations == 5
        assert "permission_revoked" in res.interpretation_cache.invalidation_reasons
    finally:
        service.close()
