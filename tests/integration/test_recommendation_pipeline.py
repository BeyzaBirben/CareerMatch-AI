import asyncio
import gc
import json
import weakref
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest

from careermatch.matching import TfidfBaseline, save_baseline
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.matching.hybrid import HybridRanker
from careermatch.planning import SearchPreferences
from careermatch.providers.jobicy.config import TURKEY_TECH
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.schemas import SearchFilters
from careermatch.services import (
    CandidateService,
    ModelResources,
    RecommendationConfig,
    RecommendationOptions,
    RecommendationService,
)
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.storage.sync import SyncCoordinator
from scripts.benchmark_storage import SyntheticBackend, listing
from scripts.recommendation_demo import demo_discovery, resume

NOW = datetime(2026, 1, 1, tzinfo=UTC)
PREFS = SearchPreferences(
    selected_roles=("Backend Developer",),
    accepted_detected_skills=("Python", "SQL", "FastAPI"),
    filters=SearchFilters(country="Türkiye", remote_only=True),
)
SYNC = RecommendationOptions(mode="live_if_due", years_experience=2)
pytestmark = pytest.mark.usefixtures("offline_provider_http")


@pytest.fixture
def setup(tmp_path):
    @contextmanager
    def make(*, budget=500, fail=False, initialize=True, capture=None):
        clock = [NOW]
        repo = JobRepository(
            Database(StorageConfig(path=tmp_path / "pool.sqlite3", mode="demo")),
            now=lambda: clock[0],
        )
        service = RecommendationService(
            repo,
            config=RecommendationConfig(pool_budget=budget),
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
            discovery=demo_discovery(repo.now, capture=capture, fail=fail),
        )
        if initialize:
            service.initialize_storage()
        try:
            yield service, clock
        finally:
            service.close()

    return make


@pytest.fixture
def profile():
    return CandidateService().analyze_resume(*resume()).profile


@pytest.mark.parametrize("language", ["en", "tr"])
def test_demo_pipeline_and_resource_reuse(setup, language):
    candidate = CandidateService().analyze_resume(*resume(language), language=language)
    options = SYNC.model_copy(update={"language": language})
    with setup() as (service, _):
        first = service.recommend(candidate.profile, PREFS, options)
        warm = service.recommend(candidate.profile, PREFS, options)
        assert first.status == warm.status == "success"
        assert first.sync.outcome == "complete" and first.sync.attempts == 4
        assert warm.sync.outcome == "deferred" and warm.sync.attempts == 0
        assert first.recommendations == warm.recommendations
        assert first.pool.stored == 6 and first.pool.fresh_active == 5
        assert first.pool.compatible == first.pool.eligible == first.pool.selected == 3
        assert first.pool.incompatible == first.pool.unknown == 1
        assert first.counts["encoder_initializations"] == first.counts["tfidf_initializations"] == 1
        assert warm.counts["encoder_initializations"] == warm.counts["tfidf_initializations"] == 0
        assert warm.counts["candidate_encodings"] == warm.counts["index_builds"] == 1
        assert first.cache.recomputed == warm.cache.hits == 3 and warm.cache.encoder_calls == 0
        assert first.model_ids == warm.model_ids and first.model_ids["backend"] == "demo"
        assert first.plan.status == "ready"
        assert [i.source_state for i in first.recommendations] == ["demo"] * 3
        top = first.recommendations[0]
        assert top.identity == "jobicy:1" and "Python" in top.skills.matched_required
        assert top.quality.configured_weights.model_dump() == {
            "retrieval": 0.50,
            "skills": 0.35,
            "experience": 0.10,
            "role": 0.05,
        }
        assert all(i.checked_at == NOW for i in first.recommendations)
        best = service.recommend(candidate.profile, PREFS, {"top_k": 1})
        assert best.pool.selected == 3 and [i.identity for i in best.recommendations] == [
            "jobicy:1"
        ]


def test_local_empty_setup_and_lease(setup, profile):
    requests = []
    with setup(initialize=False, capture=requests) as (service, _):
        assert service.recommend(profile, PREFS).status == "storage_unavailable"
        service.initialize_storage()
        assert service.recommend(profile, PREFS).status == "empty_local_pool"
        SyncCoordinator(service.repo).acquire(TURKEY_TECH)
        result = service.recommend(profile, PREFS, SYNC)
        assert result.sync.outcome == "already_running" and not result.recommendations
        assert not requests and not result.counts["encoder_initializations"]


def test_no_implicit_role_or_live_access(setup, profile):
    with setup() as (service, _):
        for prefs, opts, status in [
            (None, SYNC, "invalid_preferences"),
            (SearchPreferences(), SYNC, "role_selection_required"),
            (PREFS, {"top_k": 51}, "invalid_preferences"),
        ]:
            result = service.recommend(profile, prefs, opts)
            assert result.status == status and not result.sync.attempts


def test_pool_budget_and_strict_filters(setup, profile):
    with setup(budget=2) as (service, _):
        result = service.recommend(profile, PREFS, SYNC)
        assert result.pool.eligible == 3 and result.pool.selected == 2 and result.pool.omitted == 1
        assert result.pool == service.recommend(profile, PREFS).pool
        for opts, status in [
            ({"work_modes": ["onsite"]}, "no_jobs_matching_filters"),
            ({"employment_types": ["internship"]}, "no_jobs_matching_filters"),
            ({"city": "Berlin"}, "no_jobs_matching_filters"),
            ({"providers": ["lever"]}, "no_jobs_matching_filters"),
        ]:
            result = service.recommend(
                profile, PREFS.model_copy(update={"filters": SearchFilters(**opts)})
            )
            assert result.status == status and not result.recommendations
        recent = service.recommend(
            profile,
            PREFS.model_copy(update={"filters": SearchFilters(country="Türkiye", max_age_days=2)}),
        )
        assert recent.pool.eligible == 2 and "jobicy:1" not in [
            i.identity for i in recent.recommendations
        ]


@pytest.mark.parametrize("change", ["closed", "expired", "revoked", "edited", "deleted"])
def test_final_snapshot_invalidates_pool(setup, profile, monkeypatch, change):
    with setup() as (service, clock):
        original = HybridRanker.rank

        def rank(self, *args, **kwargs):
            items = original(self, *args, **kwargs)
            clock[0] += timedelta(seconds=1)
            if change == "expired":
                clock[0] += timedelta(hours=6)
            elif change == "closed":
                service.repo.observe([StatusEntry(id=1, status="closed", checked_at=clock[0])])
            elif change == "revoked":
                service.repo.revoke_and_purge("jobicy")
            elif change == "deleted":
                service.repo.delete_job("jobicy:1")
            else:
                service.repo.upsert([listing(1, clock[0], "Updated job content")])
            return items

        monkeypatch.setattr(HybridRanker, "rank", rank)
        result = service.recommend(profile, PREFS, SYNC)
        assert result.status == "pool_changed" and not result.recommendations


def test_model_failure_recovery(setup, profile, monkeypatch):
    with setup() as (service, _):

        def fail(*args, **kwargs):
            raise EmbeddingError(EmbeddingErrorCode.MODEL_UNAVAILABLE)

        with monkeypatch.context() as patch:
            patch.setattr(SemanticEncoder, "__init__", fail)
            result = service.recommend(profile, PREFS, SYNC)
            assert (
                result.status == "model_unavailable" and result.counts["tfidf_initializations"] == 1
            )
        recovered = service.recommend(profile, PREFS)
        assert recovered.status == "success" and recovered.counts["tfidf_initializations"] == 0


@pytest.mark.parametrize("fresh", [True, False])
def test_timeout_fallback(setup, profile, fresh):
    with setup(fail=True) as (service, _):
        service.repo.upsert([listing(1, NOW)])
        if fresh:
            service.repo.observe([StatusEntry(id=1, status="active", checked_at=NOW)])
        result = service.recommend(profile, PREFS, SYNC)
        assert result.sync.errors and result.sync.attempts > 0
        assert result.status == ("partial_success" if fresh else "no_fresh_active_jobs")
        assert bool(result.recommendations) == fresh


def test_concurrent_sessions_and_privacy(setup, caplog, monkeypatch):
    messages = []
    send = httpx.MockTransport.handle_async_request

    async def capture(transport, request):
        assert request.method == "GET" and not request.content
        messages.append((str(request.url), tuple(request.headers.items()), request.content))
        return await send(transport, request)

    monkeypatch.setattr(httpx.MockTransport, "handle_async_request", capture)
    sentinels = (
        "SentinelPersonViolet",
        "violet@example.test",
        "555-010-4455",
        "privatePhrase",
        "12345678-1234-4234-9234-123456789abc",
        "privateKeyword",
    )
    requests = []
    with setup(capture=requests) as (service, _):
        engine = CandidateService()
        first_bytes, first_name = resume(text="Python FastAPI SQL. " + " ".join(sentinels[:4]))
        alpha = engine.analyze_resume(first_bytes, "VioletFile-" + first_name)
        a = alpha.profile.model_copy(update={"profile_id": UUID(sentinels[4])})
        second_marker = "SentinelSecondQuartz"
        second_document = resume("tr", f"{second_marker} Docker ve Kubernetes kullandım.")
        b = engine.analyze_resume(second_document[0], "QuartzFile-" + second_document[1]).profile
        pa = SearchPreferences(
            selected_roles=("Backend Developer",),
            additional_confirmed_skills=("Python",),
            filters=SearchFilters(country="Türkiye", keywords=(sentinels[-1],)),
        )
        pb = SearchPreferences(selected_roles=("DevOps Engineer",), excluded_skills=("Docker",))
        initial = service.recommend(a, pa, RecommendationOptions(mode="live_if_due"))
        service.resources.reset()

        async def both(first_profile, second_profile):
            with pytest.raises(RuntimeError, match="recommend_async"):
                service.recommend(first_profile, pa)
            return await asyncio.gather(
                service.recommend_async(first_profile, pa),
                service.recommend_async(second_profile, pb),
            )

        left, right = asyncio.run(both(a, b))
        assert initial.status == left.status == right.status == "success"
        assert sum(r.counts["encoder_initializations"] for r in (left, right)) == 1
        assert left.recommendations == initial.recommendations
        assert left.recommendations != right.recommendations
        assert all(i.evidence.absolute_suitability == "undetermined" for i in right.recommendations)
        assert "plan" not in dict(left) and "profile" not in dict(alpha)
        with service.repo.db.connection() as conn:
            saved = "\n".join(conn.iterdump())
            assert (
                conn.execute(
                    "SELECT count(*) FROM embeddings WHERE job NOT LIKE 'jobicy:%'"
                ).fetchone()[0]
                == 0
            )
        assert messages and len(messages) == len(requests)
        for raw in (first_bytes, second_document[0]):
            assert raw.hex().upper() not in saved
        public = str(messages) + left.model_dump_json() + right.model_dump_json() + caplog.text
        assert all(name not in public + saved for name in ("VioletFile-", "QuartzFile-"))
        assert all(s not in public + saved + repr(vars(service.resources)) for s in sentinels)
        assert second_marker not in public + saved + repr(vars(service.resources))
        assert all(term not in str(requests).lower() for term in ("python", "docker", "backend"))
        assert requests and not left.sync.attempts and not right.sync.attempts
        candidates = (weakref.ref(a), weakref.ref(b))
        del a, b, alpha
        gc.collect()
        assert all(ref() is None for ref in candidates)


def test_explicit_top_k_above_implicit_filter_default(setup, profile):
    with setup() as (service, _):
        service.repo.upsert([listing(i, NOW) for i in range(1, 17)])
        service.repo.observe(
            [StatusEntry(id=i, status="active", checked_at=NOW) for i in range(1, 17)]
        )
        result = service.recommend(profile, PREFS, {"top_k": 15})
        assert result.pool.selected == 16
        assert result.plan.filters.max_results == len(result.recommendations) == 15
        small = PREFS.model_copy(update={"filters": SearchFilters(max_results=3)})
        assert len(service.recommend(profile, small).recommendations) == 3


def test_high_relative_score_only_text(setup, profile):
    with setup() as (service, _):
        service.repo.upsert(
            [
                listing(1, NOW, "Build backend services with Python and FastAPI."),
                listing(2, NOW, "Coordinate editorial meetings."),
            ]
        )
        service.repo.observe([StatusEntry(id=i, status="active", checked_at=NOW) for i in (1, 2)])
        result = service.recommend(profile, PREFS, {"language": "tr"})
        row = result.recommendations[0]
        assert row.relative_score > 0.9 and row.quality.available_weight == 0.5
        assert row.evidence.ranking_basis == "retrieval_only" and row.evidence_limitation
        assert (
            row.evidence.requirement_evidence == "not_assessable"
            and not row.skills.missing_required
        )


def test_partial_feed_preserves_verified_jobs(setup, profile):
    with setup() as (service, _):
        service.discovery = demo_discovery(service.repo.now, failed_geo="emea")
        result = service.recommend(profile, PREFS, SYNC)
        assert result.status == "partial_success" and result.sync.outcome == "partial"
        assert result.sync.errors and result.pool.selected == 3


def test_corrupt_unknown_and_unverified_rows_excluded(setup, profile):
    with setup() as (service, _):
        service.repo.upsert([listing(i, NOW) for i in range(1, 5)])
        service.repo.observe([StatusEntry(id=i, status="active", checked_at=NOW) for i in (1, 2)])
        service.repo.observe([StatusEntry(id=3, status="unknown", checked_at=NOW)])
        with service.repo.db.transaction() as conn:
            conn.execute("UPDATE jobs SET payload='{}' WHERE id='jobicy:2'")
        result = service.recommend(profile, PREFS)
        assert result.pool.invalid == 1 and result.pool.stored == 4
        assert [row.identity for row in result.recommendations] == ["jobicy:1"]
        service.repo.revoke_and_purge("jobicy")
        denied = service.recommend(profile, PREFS, SYNC)
        assert denied.sync.outcome == "permission_denied" and not denied.recommendations


def test_geographically_empty(setup, profile):
    with setup() as (service, _):
        result = service.recommend(
            profile, PREFS.model_copy(update={"filters": SearchFilters(country="Atlantis")}), SYNC
        )
        assert result.status == "no_geographically_eligible_jobs"
        assert result.pool.unknown and result.pool.selected == 0


def test_approved_training_fallback_and_cache_fingerprint(setup, profile, tmp_path, monkeypatch):
    import careermatch.services.resources as resources

    class SecondBackend(SyntheticBackend):
        pass

    monkeypatch.setattr(resources, "DEFAULT_ARTIFACT_ROOT", tmp_path)
    with setup() as (service, _):
        result = service.recommend(profile, PREFS, SYNC)
        assert result.status == "success" and result.counts["tfidf_fits"] == 1
        assert service.recommend(profile, PREFS).counts["tfidf_fits"] == 0
        second = RecommendationService(
            service.repo, resources=ModelResources(service.repo, demo_backend=SecondBackend())
        )
        try:
            changed = second.recommend(profile, PREFS)
            assert changed.status == "success" and changed.cache.misses == result.pool.selected
            assert result.model_ids["semantic"] != changed.model_ids["semantic"]
        finally:
            second.close()


def test_failed_inference_reports_only_its_own_work(setup, profile, monkeypatch):
    with setup() as (service, _):
        first = service.recommend(profile, PREFS, SYNC)
        assert first.cache.recomputed == 3

        def fail(*args, **kwargs):
            raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)

        with monkeypatch.context() as patch:
            patch.setattr(SemanticEncoder, "encode_candidate", fail)
            failed = service.recommend(profile, PREFS)
            assert failed.status == "resource_limit" and not failed.recommendations
            assert failed.counts["candidate_encodings"] == 1
            assert failed.cache.hits == 3 and failed.cache.recomputed == 0
        with monkeypatch.context() as patch:
            patch.setattr(HybridRanker, "build_index", fail)
            failed = service.recommend(profile, PREFS)
            assert failed.cache.requested == failed.counts["candidate_encodings"] == 0


def test_demo_and_live_storage_cannot_mix(tmp_path):
    path = tmp_path / "isolated.sqlite3"
    demo = Database(StorageConfig(path=path, mode="demo"))
    demo.initialize()
    repo = JobRepository(Database(StorageConfig(path=path, mode="live")))
    with pytest.raises(ValueError):
        ModelResources(repo, demo_backend=SyntheticBackend())
    with pytest.raises(ValueError):
        repo.list_jobs()


def test_training_only_cold_start(setup, profile, tmp_path, monkeypatch):
    from pathlib import Path

    import careermatch.matching.corpus as corpus
    import careermatch.matching.evaluation as evaluation
    from careermatch.services import resources

    training = tmp_path / "training.json"
    training.write_bytes(corpus.TRAINING_FILE.read_bytes())
    monkeypatch.setattr(corpus, "TRAINING_FILE", training)
    monkeypatch.setattr(evaluation, "load_evaluation_fixtures", pytest.fail)
    read = Path.read_text

    def without_evaluation(path, *args, **kwargs):
        if path.name == "evaluation.json":
            raise FileNotFoundError("Synthetic training-only installation")
        return read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", without_evaluation)
    monkeypatch.setattr(resources, "DEFAULT_ARTIFACT_ROOT", tmp_path)
    with setup() as (service, _):
        result = service.recommend(profile, PREFS, SYNC)
        assert result.status == "success"
        assert result.counts["tfidf_fits"] == 1
        assert result.model_ids["tfidf"] == resources.BASELINE_ID


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        ("absent", "INVALID_TRAINING_CORPUS"),
        ("malformed", "INVALID_TRAINING_CORPUS"),
        ("changed", "INVALID_TRAINING_CORPUS"),
        ("duplicate", "INVALID_TRAINING_CORPUS"),
        ("invalid_entry", "INVALID_TRAINING_CORPUS"),
        ("wrong_split", "INVALID_TRAINING_CORPUS"),
        ("artifact", "INVALID_TFIDF_ARTIFACT"),
        ("wrong_model", "INVALID_TFIDF_ARTIFACT"),
        ("wrong_corpus", "INVALID_TRAINING_CORPUS"),
        ("runtime", "INCOMPATIBLE_TFIDF_ARTIFACT"),
    ],
)
def test_lexical_integrity_failure_and_retry(setup, profile, tmp_path, monkeypatch, fault, code):
    from careermatch.matching import corpus, tfidf_baseline
    from careermatch.services import resources

    approved = corpus.load_approved_training_corpus()
    contents = corpus.TRAINING_FILE.read_bytes()
    training = tmp_path / "training.json"
    artifact = tmp_path / (resources.BASELINE_ID + ".json")
    monkeypatch.setattr(corpus, "TRAINING_FILE", training)
    monkeypatch.setattr(resources, "DEFAULT_ARTIFACT_ROOT", tmp_path)
    payload = json.loads(contents)
    if fault == "changed":
        payload["documents"][0] += " synthetic change"
    elif fault == "duplicate":
        payload["documents"].append(payload["documents"][0])
    elif fault == "invalid_entry":
        payload["documents"][0] = None
    elif fault == "wrong_split":
        payload["split"] = "test"
    if fault != "absent":
        training.write_bytes(contents)
    if fault in {"changed", "duplicate", "invalid_entry", "wrong_split"}:
        training.write_text(json.dumps(payload), encoding="utf-8")
    elif fault == "malformed":
        training.write_bytes(b"{")
    elif fault == "artifact":
        artifact.write_bytes(b"{")
    elif fault in {"wrong_model", "wrong_corpus"}:
        if fault == "wrong_corpus":
            approved = approved.model_copy(update={"documents": ("test document",)})
        model = TfidfBaseline({"ngram_range": (1, 1)}).fit(approved)
        save_baseline(model, root=tmp_path).rename(artifact)

    with setup() as (service, _):
        with monkeypatch.context() as patch:
            if fault == "runtime":
                patch.setattr(tfidf_baseline, "version", lambda name: "0.0.0")
            failed = service.recommend(profile, PREFS, SYNC)
        assert failed.status == "model_unavailable" and not failed.recommendations
        assert code in failed.warnings
        if artifact.exists():
            if fault == "artifact":
                assert artifact.read_bytes() == b"{"
            assert failed.counts["tfidf_fits"] == 0
            artifact.unlink()
        training.write_bytes(contents)
        recovered = service.recommend(profile, PREFS)
        assert recovered.status == "success"
        assert recovered.model_ids["tfidf"] == resources.BASELINE_ID


@pytest.mark.parametrize("language", ["en", "tr"])
def test_approved_loaded_and_fitted_rankings(setup, tmp_path, monkeypatch, language):
    from careermatch.matching import corpus
    from careermatch.services import resources

    monkeypatch.setattr(resources, "DEFAULT_ARTIFACT_ROOT", tmp_path)
    candidate = CandidateService().analyze_resume(*resume(language), language=language).profile
    with setup() as (service, _):
        first = service.recommend(candidate, PREFS, SYNC.model_copy(update={"language": language}))
        assert first.status == "success" and first.counts["tfidf_fits"] == 1
        baseline = service.resources.ranker(language, {}, {}, {}).baseline
        save_baseline(baseline, root=tmp_path)
        service.resources.reset()
        monkeypatch.setattr(corpus, "TRAINING_FILE", tmp_path / "absent.json")
        local = SYNC.model_copy(update={"mode": "local", "language": language})
        loaded = service.recommend(candidate, PREFS, local)
        assert loaded.status == "success" and loaded.counts["tfidf_fits"] == 0
        assert loaded.model_ids == first.model_ids
        assert loaded.recommendations == first.recommendations


def test_concurrent_profiles_share_only_compatible_job_vectors(setup, profile):
    with setup() as (service, _):
        initial = service.recommend(profile, PREFS, SYNC)
        other = RecommendationService(
            service.repo,
            resources=ModelResources(
                service.repo, profile="experimental-1.1.0", demo_backend=SyntheticBackend()
            ),
        )
        second = CandidateService().analyze_resume(*resume("tr"), language="tr").profile

        async def run():
            return await asyncio.gather(
                service.recommend_async(profile, PREFS, SYNC.model_copy(update={"mode": "local"})),
                other.recommend_async(second, PREFS, {"language": "tr"}),
            )

        try:
            left, right = asyncio.run(run())
            assert left.status == right.status == "success"
            assert left.recommendations == initial.recommendations
            assert left.model_ids["matching_profile"] == "legacy"
            assert right.model_ids["matching_profile"] == "experimental-1.1.0"
            identities = {row.identity for row in initial.recommendations}
            assert identities == {row.identity for row in right.recommendations}
            assert left.cache.hits == right.cache.hits == len(identities)
            assert left.model_ids["semantic"] == right.model_ids["semantic"]
            assert left.counts["candidate_encodings"] == right.counts["candidate_encodings"] == 1
        finally:
            other.close()


@pytest.fixture
def seniority_pool(setup):
    requests = []
    with setup(budget=2, capture=requests) as (service, _):
        rows = []
        cases = (
            ("Junior Backend Engineer", "Any", "Anywhere", "active"),
            ("Senior Backend Developer", "Senior", "Anywhere", "active"),
            ("Backend Engineer", "Any", "Anywhere", "active"),
            ("Staff Backend Engineer", "Junior", "Anywhere", "active"),
            ("Junior Backend Developer", "Entry-Level", "United States", "active"),
            ("Junior Backend Engineer", "Junior", "Anywhere", "closed"),
        )
        for i, (title, label, geo, _) in enumerate(cases, 1):
            row = listing(i, NOW, "Requirements: Python. At least 3 years of experience.")
            job = row.job.model_copy(update={"title": title})
            metadata = row.metadata.model_copy(update={"geography": geo, "seniority": label})
            rows.append(row.model_copy(update={"job": job, "metadata": metadata}))
        assert service.repo.upsert(rows)["inserted"] == len(cases)
        service.repo.observe(
            [
                StatusEntry(id=i, status=case[3], checked_at=NOW)
                for i, case in enumerate(cases, 1)
            ]
        )
        yield service
        assert requests == []


@pytest.mark.parametrize(
    "levels,eligible,returned,excluded",
    [
        ((), 4, None, 0),
        (("junior",), 1, {"jobicy:1"}, 3),
        (("senior",), 1, {"jobicy:2"}, 3),
        (("unknown",), 1, {"jobicy:3"}, 3),
        (("junior", "unknown"), 2, {"jobicy:1", "jobicy:3"}, 2),
        (("staff",), 0, set(), 4),
        (("director",), 0, set(), 4),
    ],
)
def test_seniority_eligibility_before_pool_budget(
    seniority_pool, profile, levels, eligible, returned, excluded
):
    filters = PREFS.filters.model_copy(update={"seniority_levels": levels})
    prefs = PREFS.model_copy(update={"filters": filters})
    result = seniority_pool.recommend(profile, prefs, {"top_k": 2, "years_experience": 2})
    assert result.status == ("success" if eligible else "no_jobs_matching_filters")
    assert result.plan.filters.seniority_levels == levels
    assert result.pool.stored == 6 and result.pool.fresh_active == 5
    assert result.pool.eligible == eligible
    assert result.pool.seniority_excluded == excluded
    assert result.pool.seniority_conflicting == 1
    assert result.pool.seniority_unknown == 1
    assert result.pool.selected == min(2, eligible)
    assert result.sync.attempts == 0
    items = result.recommendations
    if returned is not None:
        assert {item.identity for item in items} == returned
    for item in items:
        assert item.role_evidence.role_id == "backend_developer"
        assert item.role_evidence.original_title == item.title
        assert item.components.role == pytest.approx(1)
        assert item.components.experience == pytest.approx(2 / 3)
        assert item.requirements.minimum_years == 3
        expected = (
            "unrestricted"
            if not levels
            else "unknown_included"
            if item.identity == "jobicy:3"
            else "matched"
        )
        assert item.seniority_compatibility == expected
