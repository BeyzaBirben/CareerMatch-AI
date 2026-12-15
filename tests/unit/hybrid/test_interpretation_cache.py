from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from pydantic import ValidationError

from careermatch.contracts.titles import RoleEvidence, SeniorityEvidence
from careermatch.matching.hybrid.interpretation_cache import (
    InterpretationCacheMetrics,
    JobInterpretationCache,
    job_cache_key,
)
from careermatch.matching.hybrid.models import JobRequirements, Requirement
from careermatch.planning import load_role_catalog
from careermatch.schemas import CanonicalJob
from careermatch.skills import load_taxonomy


def make_job(**overrides) -> CanonicalJob:
    base = {
        "source": "jobicy",
        "external_id": "101",
        "source_state": "demo",
        "title": "Senior Backend Developer",
        "company": "Synthetic Labs",
        "description": "Requirements: Python and SQL. Minimum 3 years experience.",
        "url": "https://jobicy.com/jobs/101-senior-backend",
        "location_text": "Anywhere",
        "work_mode": "remote",
        "employment_type": "full_time",
        "posted_at": datetime(2026, 12, 10, tzinfo=UTC),
        "updated_at": datetime(2026, 12, 11, tzinfo=UTC),
        "fetched_at": datetime(2026, 12, 12, tzinfo=UTC),
        "description_quality": "full",
        "required_skills": ("Python",),
        "preferred_skills": ("Docker",),
        "years_required": 3.0,
    }
    base.update(overrides)
    return CanonicalJob(**base)


def make_interpreter_id(**overrides) -> dict[str, str]:
    payload = {
        "ranker_class": "HybridRanker",
        "profile_version": "legacy",
        "interpreter_class": "RequirementInterpreter",
        "interpreter_version": "bilingual-1",
        "extractor_class": "SkillExtractor",
        "taxonomy_sha256": "a" * 64,
        "role_catalog_sha256": "b" * 64,
    }
    payload.update(overrides)
    return payload


def make_values(
    years: float = 3.0, *, skill_count: int = 0
) -> tuple[JobRequirements, RoleEvidence, SeniorityEvidence]:
    units = tuple(
        Requirement(
            category="required",
            skills=(f"Skill{i}",),
            source="description",
            locations=((i, i + 5),),
        )
        for i in range(skill_count)
    )
    req = JobRequirements(
        units=units,
        unknown=(),
        minimum_years=years,
        experience_scope="general",
        warnings=(),
    )
    role = RoleEvidence(
        original_title="Senior Backend Developer",
        role_id="backend_developer",
        display_name="Backend Developer",
        display_name_tr="Backend Geliştirici",
        status="exact",
        method="catalog",
        reason_codes=("TITLE_CATALOG_MATCH",),
    )
    seniority = SeniorityEvidence(
        provider_label="Senior",
        title_levels=("senior",),
        title_level="senior",
        provider_level="senior",
        employment_level=None,
        level="senior",
        status="known",
        source="multiple",
    )
    return req, role, seniority


def test_hit_miss_metrics_and_immutability():
    cache = JobInterpretationCache(max_entries=8, max_bytes=16384)
    job = make_job()
    key = job_cache_key(job, make_interpreter_id(), provider_seniority="Senior")
    calls = 0

    def compute():
        nonlocal calls
        calls += 1
        return make_values()

    first_metrics = InterpretationCacheMetrics()
    first = cache.get_or_compute(
        key,
        source=job.source,
        source_state=job.source_state,
        description_quality=job.description_quality,
        compute=compute,
        metrics=first_metrics,
    )
    second_metrics = InterpretationCacheMetrics()
    second = cache.get_or_compute(
        key,
        source=job.source,
        source_state=job.source_state,
        description_quality=job.description_quality,
        compute=compute,
        metrics=second_metrics,
    )
    assert calls == 1
    assert (first_metrics.requested, first_metrics.misses, first_metrics.hits) == (1, 1, 0)
    assert (first_metrics.interpreter_calls, first_metrics.insertions) == (1, 1)
    assert (second_metrics.requested, second_metrics.misses, second_metrics.hits) == (1, 0, 1)
    assert (second_metrics.interpreter_calls, second_metrics.insertions) == (0, 0)
    assert first_metrics.interpretation_seconds >= 0.0
    assert second_metrics.lookup_seconds >= 0.0
    assert first == second

    with pytest.raises(FrozenInstanceError):
        first.requirements = make_values(1.0)[0]
    with pytest.raises(ValidationError):
        first.requirements.minimum_years = 9.0
    with pytest.raises(ValidationError):
        first.role_evidence.role_id = "frontend_developer"
    with pytest.raises(ValidationError):
        first.seniority.level = "junior"


def test_cache_key_sensitive_to_every_interpretation_input_and_ignores_timestamps():
    base_job = make_job()
    base_id = make_interpreter_id()
    base_key = job_cache_key(base_job, base_id, provider_seniority="Senior")

    later_timestamps = make_job(
        posted_at=base_job.posted_at + timedelta(days=2),
        updated_at=base_job.updated_at + timedelta(days=2),
        fetched_at=base_job.fetched_at + timedelta(days=2),
    )
    assert job_cache_key(later_timestamps, base_id, provider_seniority="Senior") == base_key

    variants = (
        job_cache_key(make_job(external_id="102"), base_id, provider_seniority="Senior"),
        job_cache_key(
            make_job(source="lever", url="https://jobs.lever.co/x/1"),
            base_id,
            provider_seniority="Senior",
        ),
        job_cache_key(make_job(source_state="live"), base_id, provider_seniority="Senior"),
        job_cache_key(make_job(title="Backend Developer"), base_id, provider_seniority="Senior"),
        job_cache_key(
            make_job(description="Requirements: Python and FastAPI."),
            base_id,
            provider_seniority="Senior",
        ),
        job_cache_key(
            make_job(description="", description_quality="missing"),
            base_id,
            provider_seniority="Senior",
        ),
        job_cache_key(make_job(required_skills=("Go",)), base_id, provider_seniority="Senior"),
        job_cache_key(
            make_job(preferred_skills=("Kubernetes",)), base_id, provider_seniority="Senior"
        ),
        job_cache_key(make_job(years_required=5.0), base_id, provider_seniority="Senior"),
        job_cache_key(
            make_job(employment_type="internship"), base_id, provider_seniority="Senior"
        ),
        job_cache_key(base_job, base_id, provider_seniority="Junior"),
        job_cache_key(
            base_job, base_id, provider_seniority="Senior", cache_version="job-interp-cache-v2"
        ),
        job_cache_key(
            base_job,
            make_interpreter_id(profile_version="experimental-1.2.0"),
            provider_seniority="Senior",
        ),
        job_cache_key(
            base_job,
            make_interpreter_id(taxonomy_sha256="c" * 64),
            provider_seniority="Senior",
        ),
        job_cache_key(
            base_job,
            make_interpreter_id(role_catalog_sha256="d" * 64),
            provider_seniority="Senior",
        ),
    )
    assert all(variant != base_key for variant in variants)
    assert len(set(variants)) == len(variants)


def test_lru_entry_and_byte_bounds_and_oversized_entry():
    cache = JobInterpretationCache(max_entries=2, max_bytes=32768)
    for idx in (1, 2):
        cache.get_or_compute(
            f"k{idx}",
            source="jobicy",
            source_state="demo",
            description_quality="full",
            compute=lambda y=idx: make_values(float(y)),
        )
    cache.get_or_compute(
        "k1",
        source="jobicy",
        source_state="demo",
        description_quality="full",
        compute=lambda: (_ for _ in ()).throw(AssertionError("Expected cache hit")),
    )
    m3 = InterpretationCacheMetrics()
    cache.get_or_compute(
        "k3",
        source="jobicy",
        source_state="demo",
        description_quality="full",
        compute=lambda: make_values(3.0),
        metrics=m3,
    )
    snap = cache.snapshot()
    assert snap.entries == 2 and snap.total_evictions == 1 and m3.evictions == 1
    calls = []
    cache.get_or_compute(
        "k2",
        source="jobicy",
        source_state="demo",
        description_quality="full",
        compute=lambda: calls.append("recomputed") or make_values(2.0),
    )
    assert calls == ["recomputed"]

    tiny = JobInterpretationCache(max_entries=10, max_bytes=1024)
    tiny.get_or_compute(
        "oversized",
        source="jobicy",
        source_state="demo",
        description_quality="full",
        compute=lambda: make_values(4.0, skill_count=12),
    )
    assert tiny.snapshot().entries == 0 and tiny.snapshot().payload_bytes == 0

    byte_limited = JobInterpretationCache(max_entries=10, max_bytes=1200)
    for idx in (1, 2):
        byte_limited.get_or_compute(
            f"b{idx}",
            source="jobicy",
            source_state="demo",
            description_quality="full",
            compute=lambda y=idx: make_values(float(y)),
        )
    assert byte_limited.snapshot().entries == 1
    assert byte_limited.snapshot().payload_bytes <= 1200
    assert byte_limited.snapshot().total_evictions == 1


def test_failed_computation_not_cached_and_retry_succeeds():
    cache = JobInterpretationCache()
    attempts = 0

    def flaky():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("transient interpretation failure")
        return make_values(2.0)

    m_fail = InterpretationCacheMetrics()
    with pytest.raises(RuntimeError):
        cache.get_or_compute(
            "flaky",
            source="jobicy",
            source_state="demo",
            description_quality="full",
            compute=flaky,
            metrics=m_fail,
        )
    assert cache.snapshot().entries == 0
    assert m_fail.misses == 1 and m_fail.interpreter_calls == 1 and m_fail.insertions == 0

    m_ok = InterpretationCacheMetrics()
    result = cache.get_or_compute(
        "flaky",
        source="jobicy",
        source_state="demo",
        description_quality="full",
        compute=flaky,
        metrics=m_ok,
    )
    assert result.requirements.minimum_years == 2.0
    assert cache.snapshot().entries == 1
    assert m_ok.insertions == 1


def test_concurrent_clear_prevents_stale_publication_and_supports_parallel_reads():
    cache = JobInterpretationCache()
    barrier = Barrier(2)

    def slow_compute():
        barrier.wait(timeout=5)
        barrier.wait(timeout=5)
        return make_values(1.0)

    def invalidator():
        barrier.wait(timeout=5)
        cache.clear(reason="manual_clear")
        barrier.wait(timeout=5)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(
            cache.get_or_compute,
            "race-key",
            source="jobicy",
            source_state="demo",
            description_quality="full",
            compute=slow_compute,
        )
        f2 = pool.submit(invalidator)
        assert f1.result().requirements.minimum_years == 1.0
        f2.result()
    assert cache.snapshot().entries == 0

    src_barrier = Barrier(2)

    def slow_source_compute():
        src_barrier.wait(timeout=5)
        src_barrier.wait(timeout=5)
        return make_values(2.0)

    def source_invalidator():
        src_barrier.wait(timeout=5)
        cache.invalidate_source("jobicy", reason="permission_revoked")
        src_barrier.wait(timeout=5)

    with ThreadPoolExecutor(max_workers=2) as pool:
        s1 = pool.submit(
            cache.get_or_compute,
            "race-source-key",
            source="jobicy",
            source_state="demo",
            description_quality="full",
            compute=slow_source_compute,
        )
        s2 = pool.submit(source_invalidator)
        assert s1.result().requirements.minimum_years == 2.0
        s2.result()
    assert cache.snapshot().entries == 0

    cache.get_or_compute(
        "shared-key",
        source="jobicy",
        source_state="demo",
        description_quality="full",
        compute=lambda: make_values(3.0),
    )

    def reader(_):
        metrics = InterpretationCacheMetrics()
        item = cache.get_or_compute(
            "shared-key",
            source="jobicy",
            source_state="demo",
            description_quality="full",
            compute=lambda: (_ for _ in ()).throw(AssertionError("Must hit")),
            metrics=metrics,
        )
        return item.requirements.minimum_years, metrics.hits

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(reader, range(16)))
    assert all(years == 3.0 and hits == 1 for years, hits in outcomes)


def test_taxonomy_and_catalog_real_objects_produce_distinct_keys():
    taxonomy = load_taxonomy()
    catalog = load_role_catalog(taxonomy=taxonomy)
    altered_catalog = catalog.model_copy(
        update={
            "roles": (
                catalog.roles[0].model_copy(update={"title": "Senior Backend Specialist"}),
                *catalog.roles[1:],
            )
        }
    )
    job = make_job()
    from careermatch.matching.hybrid.interpretation_cache import model_fingerprint

    k1 = job_cache_key(
        job,
        make_interpreter_id(
            taxonomy_sha256=model_fingerprint(taxonomy),
            role_catalog_sha256=model_fingerprint(catalog),
        ),
    )
    k2 = job_cache_key(
        job,
        make_interpreter_id(
            taxonomy_sha256=model_fingerprint(taxonomy),
            role_catalog_sha256=model_fingerprint(altered_catalog),
        ),
    )
    assert k1 != k2


def test_version_bump_invalidates_obsolete_twenty_year_cache_entry():
    from careermatch.matching.hybrid.requirements import RequirementInterpreter
    from careermatch.skills import SkillExtractor

    interpreter = RequirementInterpreter(SkillExtractor())
    assert interpreter.version == "bilingual-2"
    cache = JobInterpretationCache()
    job = make_job(
        external_id="162100",
        title="Product Engineer (all levels)",
        description=(
            "We hire at all levels, from new graduates to product leaders with 20 years "
            "of experience."
        ),
        years_required=None,
    )
    old_key = job_cache_key(
        job,
        make_interpreter_id(interpreter_version="bilingual-1"),
        provider_seniority="Any",
    )
    cache.get_or_compute(
        old_key,
        source=job.source,
        source_state=job.source_state,
        description_quality=job.description_quality,
        compute=lambda: make_values(20.0),
    )
    new_key = job_cache_key(
        job,
        make_interpreter_id(interpreter_version=interpreter.version),
        provider_seniority="Any",
    )
    assert old_key != new_key
    fresh_metrics = InterpretationCacheMetrics()
    fresh = cache.get_or_compute(
        new_key,
        source=job.source,
        source_state=job.source_state,
        description_quality=job.description_quality,
        compute=lambda: (
            interpreter.interpret(job),
            make_values()[1],
            make_values()[2],
        ),
        metrics=fresh_metrics,
    )
    assert fresh_metrics.hits == 0 and fresh_metrics.misses == 1
    assert fresh.requirements.minimum_years is None
    assert fresh.requirements.interpretation_version == "bilingual-2"
