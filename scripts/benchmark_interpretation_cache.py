import argparse
import asyncio
import ctypes
import json
import math
import os
import statistics
import tracemalloc
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.hybrid.requirements import RequirementInterpreter
from careermatch.planning import SearchPreferences
from careermatch.providers.jobicy.config import TURKEY_TECH
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.providers.jobicy.normalizer import normalize_jobicy
from careermatch.schemas import CandidateProfile, SearchFilters, SourceState
from careermatch.services import ModelResources, RecommendationOptions, RecommendationService
from careermatch.services.models import RecommendationConfig
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.ui.diagnostics import skill_gaps
from scripts.benchmark_storage import SyntheticBackend

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "task17h"
NOW = datetime(2026, 12, 15, tzinfo=UTC)

ROLE_TEMPLATES = (
    ("Backend Developer", "Junior", "Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", 3),
    ("Frontend Developer", "Mid Level", "TypeScript", "React", "JavaScript", "Docker", "Git", 2),
    (
        "Machine Learning Engineer",
        "Senior",
        "Python",
        "PyTorch",
        "TensorFlow",
        "Docker",
        "Kubernetes",
        4,
    ),
    ("Data Analyst", "Mid Level", "SQL", "Python", "PostgreSQL", "Docker", "Git", 2),
    ("DevOps Engineer", "Senior", "Docker", "Kubernetes", "AWS", "Terraform", "Linux", 3),
    ("Mobile Developer", "Entry Level", "Kotlin", "Swift", "Flutter", "Git", "SQL", 0),
    ("Data Engineer", "Senior", "Python", "SQL", "PostgreSQL", "Spark", "AWS", 3),
    ("Full Stack Developer", "Mid Level", "JavaScript", "React", "Python", "SQL", "Docker", 2),
)

ALTERNATIVE_PAIRS = (
    ("Python", "Java"),
    ("FastAPI", "Django"),
    ("PostgreSQL", "MySQL"),
    ("AWS", "Azure"),
    ("React", "Vue.js"),
    ("Kotlin", "Swift"),
)

SENIORITY_LABELS = ("Junior", "Mid-level", "Senior", None, "Entry level", "Lead")


def process_memory() -> dict[str, int]:
    if os.name != "nt":
        return {}
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("faults", wintypes.DWORD),
            *(
                (name, ctypes.c_size_t)
                for name in ("peak_ws", "ws", "qp", "q", "np", "n", "page", "peak_page", "private")
            ),
        ]

    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x410, False, os.getpid())
    if not handle:
        return {}
    try:
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            wintypes.HANDLE(handle), ctypes.byref(counters), counters.cb
        ):
            return {}
        return {
            "rss_bytes": int(counters.ws),
            "peak_rss_bytes": int(counters.peak_ws),
            "private_bytes": int(counters.private),
        }
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def summarize(values: list[float]) -> dict[str, float | int | None]:
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return {"n": 0, "min": None, "median": None, "p95": None, "max": None, "mean": None}
    idx = max(0, min(n - 1, math.ceil(n * 0.95) - 1))
    return {
        "n": n,
        "min": ordered[0],
        "median": statistics.median(ordered),
        "p95": ordered[idx],
        "max": ordered[-1],
        "mean": statistics.mean(ordered),
    }


def build_description(index: int, band: str, turkish: bool) -> str:
    role, _sen, primary, secondary, tertiary, pref_a, pref_b, years = ROLE_TEMPLATES[
        index % len(ROLE_TEMPLATES)
    ]
    alt_a, alt_b = ALTERNATIVE_PAIRS[index % len(ALTERNATIVE_PAIRS)]
    exp_en = (
        "No prior experience required; entry-level mentorship is available."
        if years == 0
        else f"At least {years} years of professional backend and cloud experience, "
        f"including 2 years working with {primary}."
    )
    exp_tr = (
        "Önceki iş deneyimi şartı aranmaz; yeni mezun başvurularına açıktır."
        if years == 0
        else f"En az {years} yıl profesyonel yazılım geliştirme deneyimi ve "
        f"{primary} ile en az 2 yıl aktif geliştirme tecrübesi beklenmektedir."
    )
    if index % 11 == 0:
        exp_en = (
            "Founded in 2020 with a team of 15 engineers, 24/7 uptime targets, "
            "30 days annual leave, and 6 months internal onboarding program."
        )
        exp_tr = (
            "2020 yılında kurulmuş 15 kişilik mühendislik ekibi, haftalık 40 saat "
            "esnek çalışma, 30 gün yıllık izin ve 6 aylık uyum programı sunulmaktadır."
        )
    if band == "short":
        if index % 9 == 0:
            if turkish:
                return (
                    f"Hakkımızda\nEkibimiz modern ürün geliştirme süreçlerinde "
                    f"{primary}, {pref_a} ve bulut tabanlı servisler kullanmaktadır. "
                    f"Deneyim şartı bulunmamaktadır ({index})."
                )
            return (
                f"About us\nOur infrastructure runs on {primary} and {pref_a} to deliver "
                f"internal analytics workflows for distributed teams ({index})."
            )
        if turkish:
            return (
                f"Aranan Nitelikler\n- {primary} ve {secondary} konusunda yetkin\n"
                f"- {alt_a} veya {alt_b} deneyimi\n- {exp_tr}\n"
                f"Tercihen: {pref_a} ya da {pref_b} bilgisi ({index})."
            )
        return (
            f"Requirements\n- Strong knowledge of {primary} and {secondary}\n"
            f"- Experience with {alt_a} or {alt_b}\n- {exp_en}\n"
            f"Preferred qualifications: familiarity with {pref_a} or {pref_b} ({index})."
        )
    if band == "medium":
        if turkish:
            return (
                f"İş Tanımı\n{role} pozisyonu için dağıtık sistemler geliştiren ürün "
                f"ekibimize katılacak ekip arkadaşı arıyoruz. Kod kalitesi, gözlemlenebilirlik "
                f"ve otomasyon süreçlerinde aktif sorumluluk alınacaktır.\n\n"
                f"Zorunlu Nitelikler\n"
                f"- {primary}, {secondary} ve {tertiary} teknolojilerine hakimiyet\n"
                f"- {alt_a} veya {alt_b} ile üretim ortamında servis geliştirme\n"
                f"- {exp_tr}\n\n"
                f"Tercih Edilen Nitelikler\n"
                f"- {pref_a} veya {pref_b} deneyimi artı avantaj sağlar\n"
                f"- {pref_a} şartı zorunlu değildir, ancak mikroservis mimarisi artıdır.\n\n"
                f"Yan Haklar\nTamamen uzaktan çalışma, yıllık öğrenme bütçesi ve ekip destekleri. "
                f"İlan referansı #{index}."
            )
        return (
            f"Responsibilities\nAs a {role}, you will design resilient services, "
            f"review pull requests, collaborate across product squads, and improve latency.\n\n"
            f"Required qualifications\n"
            f"- Proficiency in {primary}, {secondary}, and {tertiary}\n"
            f"- Hands-on experience with {alt_a} or {alt_b} in production environments\n"
            f"- {exp_en}\n\n"
            f"Preferred qualifications\n"
            f"- {pref_a} or {pref_b} is a plus; {pref_b} experience is preferred but not required\n"
            f"- Exposure to observability metrics, CI/CD pipelines, and automated testing.\n\n"
            f"Our technology stack\nWe run containerized workloads alongside automated audits "
            f"for listing benchmark reference #{index}."
        )
    repeat_count = 6 + (index % 5)
    if turkish:
        paragraphs = [
            f"Hakkımızda (#{index})\nKurumsal ölçekte çok dilli yazılım ve veri platformları "
            "üreten mühendislik ekibimiz farklı alanlardan uzmanları bir araya getirir. "
            "Ürün geliştirme süreçlerimizde sürdürülebilir mimari, otomatik testler ve "
            "belgelenebilir kalite standartları önceliklidir.",
            "Sorumluluklar\n"
            + " ".join(
                f"Dağıtık servis tasarımı, veri bütünlüğü denetimi ve sürüm doğrulama "
                f"süreçlerinde ekiplerle iş birliği yapılması (madde {step})."
                for step in range(1, repeat_count + 1)
            ),
            f"Zorunlu Nitelikler\n"
            f"- {primary} ve {secondary} ile temiz, test edilebilir kod geliştirme\n"
            f"- {tertiary} veri modelleme ve sorgu eniyileme deneyimi\n"
            f"- Şu teknolojilerden en az biri: {alt_a} veya {alt_b}\n"
            f"- {exp_tr}\n",
            f"Tercih Edilen Nitelikler\n"
            f"- {pref_a} veya {pref_b} üzerinde konteyner orkestrasyonu tercihen artıdır\n"
            f"- Açık kaynak araçlar ve çok dilli dokümantasyon tecrübesi\n",
            "Kullandığımız Teknolojiler ve Yan Haklar\n"
            "Ekibimiz haftalık 40 saat esnek çalışma ve yıllık 30 gün izin sunar. "
            f"Şirket içi eğitim programları 6 ay boyunca sağlanır ve {pref_b} bilgisi zorunlu "
            "değildir.",
        ]
        return "\n\n".join(paragraphs)
    paragraphs = [
        f"About us (#{index})\nOur distributed engineering organization builds "
        "privacy-aware search, retrieval, and analytics services across multilingual "
        "domains. Teams collaborate asynchronously with strong ownership and clear metrics.",
        "Responsibilities\n"
        + " ".join(
            f"Design, benchmark, and maintain fault-tolerant components while upholding "
            f"strict reproducibility and auditability standards across release cycle {step}."
            for step in range(1, repeat_count + 1)
        ),
        f"Required qualifications\n"
        f"- Strong knowledge of {primary} and {secondary} in production systems\n"
        f"- Practical background in {tertiary} schema optimization and automated tests\n"
        f"- At least one of {alt_a} or {alt_b}\n"
        f"- {exp_en}\n",
        f"Preferred qualifications\n"
        f"- {pref_a} or {pref_b} is desirable and bonus points for multi-region rollouts\n"
        f"- Experience with telemetry dashboards is nice to have and not required\n",
        "Our technology stack and benefits\n"
        "Founded in 2020 with a team of 12 engineers per squad, 40 hours per week, "
        "30 days of annual leave, and 24/7 platform monitoring support.",
    ]
    return "\n\n".join(paragraphs)


def build_listing(index: int, observed: datetime, suffix: str = "", title_prefix: str = ""):
    role, prefix_sen, *_ = ROLE_TEMPLATES[index % len(ROLE_TEMPLATES)]
    turkish = index % 2 == 1
    mod = index % 10
    band = "short" if mod < 3 else "medium" if mod < 8 else "long"
    description = build_description(index, band, turkish) + suffix
    title = f"{title_prefix}{prefix_sen} {role}" if title_prefix or index % 3 == 0 else role
    sen_meta = SENIORITY_LABELS[index % len(SENIORITY_LABELS)]
    raw = {
        "id": index,
        "jobTitle": title,
        "companyName": f"Synthetic Co {index}",
        "jobGeo": "Türkiye" if turkish and index % 4 == 1 else "Anywhere",
        "jobLevel": sen_meta,
        "jobType": ["Contract" if index % 7 == 0 else "Full-Time"],
        "pubDate": (observed - timedelta(days=index % 14)).isoformat(),
        "jobDescription": description,
        "url": f"https://jobicy.com/jobs/{index}-task17h",
    }
    return normalize_jobicy(raw, TURKEY_TECH[0], observed, SourceState.DEMO, 20000)


def build_candidates() -> list[
    tuple[str, CandidateProfile, SearchPreferences, RecommendationOptions]
]:
    specs = (
        (
            "en_backend",
            "Built Python and FastAPI microservices, SQL queries, PostgreSQL, Docker and Git.",
            ("Python", "FastAPI", "SQL", "PostgreSQL", "Docker"),
            ("Backend Developer",),
            4.0,
            "en",
        ),
        (
            "en_frontend",
            "Developed TypeScript and React web applications using JavaScript and Git.",
            ("TypeScript", "React", "JavaScript", "Git"),
            ("Frontend Developer",),
            2.0,
            "en",
        ),
        (
            "en_ml",
            "Trained Machine Learning and PyTorch models using Python and Docker.",
            ("Python", "PyTorch", "Machine Learning", "Docker"),
            ("Machine Learning Engineer",),
            3.0,
            "en",
        ),
        (
            "tr_data",
            "SQL ve Python ile PostgreSQL veritabanı analizi ve raporlama geliştirdim.",
            ("SQL", "Python", "PostgreSQL"),
            ("Data Analyst",),
            2.0,
            "tr",
        ),
        (
            "en_devops",
            "Managed AWS infrastructure, Docker containers, Kubernetes and Terraform.",
            ("AWS", "Docker", "Kubernetes", "Terraform"),
            ("DevOps Engineer",),
            None,
            "en",
        ),
        (
            "tr_mobile",
            "Kotlin, Swift ve Flutter ile yeni mezun mobil uygulama projeleri geliştirdim.",
            ("Kotlin", "Swift", "Flutter", "Git"),
            ("Mobile Developer",),
            0.0,
            "tr",
        ),
    )
    items = []
    for name, text, skills, roles, years, lang in specs:
        profile = CandidateProfile(
            source_file_type="docx" if lang == "tr" else "pdf",
            clean_text=text,
            detected_skills=skills,
            confirmed_skills=skills,
            target_roles=roles,
            years_experience=years,
            language=lang,
        )
        prefs = SearchPreferences(
            selected_roles=roles,
            accepted_detected_skills=skills,
            query_language=lang,
            filters=SearchFilters(
                remote_only=False,
                providers=("jobicy",),
                max_results=10,
            ),
        )
        opts = RecommendationOptions(
            mode="local",
            language=lang,
            top_k=10,
            years_experience=years,
        )
        items.append((name, profile, prefs, opts))
    return items


@contextmanager
def count_interpreter_calls():
    counts = {"requirement_interpret": 0, "role_interpret": 0}
    original_interpret = RequirementInterpreter.interpret
    original_role = HybridRanker.interpret_job_role

    def counted_interpret(self, job):
        counts["requirement_interpret"] += 1
        return original_interpret(self, job)

    def counted_role(self, title):
        counts["role_interpret"] += 1
        return original_role(self, title)

    RequirementInterpreter.interpret = counted_interpret
    HybridRanker.interpret_job_role = counted_role
    try:
        yield counts
    finally:
        RequirementInterpreter.interpret = original_interpret
        HybridRanker.interpret_job_role = original_role


def setup_repo(tmp_dir: Path, size: int, *, observed: datetime = NOW) -> tuple[JobRepository, list]:
    config = StorageConfig(path=tmp_dir / f"jobs_{size}.sqlite3", mode="demo")
    db = Database(config)
    db.initialize()
    repo = JobRepository(db, now=lambda: observed)
    listings = [build_listing(i, observed) for i in range(1, size + 1)]
    repo.upsert(listings)
    repo.observe(
        [StatusEntry(id=i, status="active", checked_at=observed) for i in range(1, size + 1)]
    )
    return repo, listings


def prewarm_embeddings(service: RecommendationService, profile, prefs, opts):
    service.recommend(profile, prefs, opts)
    service.resources.reset()


def extract_interp_metrics(result) -> dict | None:
    metrics = getattr(result, "interpretation_cache", None)
    if metrics is None:
        return None
    total = metrics.hits + metrics.misses
    return {
        "requested": metrics.requested,
        "hits": metrics.hits,
        "misses": metrics.misses,
        "hit_rate": metrics.hits / total if total else None,
        "interpreter_calls": metrics.interpreter_calls,
        "insertions": metrics.insertions,
        "evictions": metrics.evictions,
        "invalidations": metrics.invalidations,
        "lookup_seconds": metrics.lookup_seconds,
        "interpretation_seconds": metrics.interpretation_seconds,
    }


def run_pool_benchmark(size: int, *, mode: str, repeats: int = 5) -> dict:
    candidates = build_candidates()
    _, profile, prefs, opts = candidates[0]
    with TemporaryDirectory() as tmp:
        repo, listings = setup_repo(Path(tmp), size)
        lengths = [len(item.job.description) for item in listings]
        service = RecommendationService(
            repo,
            config=RecommendationConfig(pool_budget=max(500, size), default_top_k=10),
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        )
        try:
            prewarm_embeddings(service, profile, prefs, opts)
            tracemalloc.start()
            with count_interpreter_calls() as cold_calls:
                cold_res = service.recommend(profile, prefs, opts)
            assert cold_res.status == "success", cold_res.status
            warm_totals = []
            warm_interp_secs = []
            warm_lookup_secs = []
            warm_rank_secs = []
            warm_policy_secs = []
            warm_hits = []
            warm_misses = []
            warm_res_calls = []
            actual_warm_calls = 0
            for _ in range(repeats):
                with count_interpreter_calls() as step_calls:
                    res = service.recommend(profile, prefs, opts)
                assert res.status == "success", res.status
                actual_warm_calls += step_calls["requirement_interpret"]
                warm_totals.append(res.seconds["recommendation_total"])
                warm_interp_secs.append(res.seconds.get("job_interpretation", 0.0))
                warm_lookup_secs.append(res.seconds.get("job_interpretation_cache_lookup", 0.0))
                warm_rank_secs.append(res.seconds.get("hybrid_rank", 0.0))
                warm_policy_secs.append(res.seconds.get("ordering_policy", 0.0))
                ic = extract_interp_metrics(res)
                if ic is not None:
                    warm_hits.append(ic["hits"])
                    warm_misses.append(ic["misses"])
                    warm_res_calls.append(ic["interpreter_calls"])
            current_mem, peak_mem = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            snap_obj = getattr(service.resources, "interpretation_cache", None)
            snap = snap_obj.snapshot().__dict__ if snap_obj is not None else None
            return {
                "size": size,
                "mode": mode,
                "description_length_stats": summarize([float(v) for v in lengths]),
                "cold_after_embedding_prewarm": {
                    "seconds": dict(cold_res.seconds),
                    "counts": dict(cold_res.counts),
                    "embedding_cache": vars(cold_res.cache),
                    "interpretation_cache": extract_interp_metrics(cold_res),
                    "measured_calls": cold_calls,
                },
                "warm_repeats": {
                    "repeats": repeats,
                    "recommendation_total": summarize(warm_totals),
                    "job_interpretation": summarize(warm_interp_secs),
                    "job_interpretation_cache_lookup": summarize(warm_lookup_secs),
                    "hybrid_rank": summarize(warm_rank_secs),
                    "ordering_policy": summarize(warm_policy_secs),
                    "total_measured_requirement_interpret_calls": actual_warm_calls,
                    "reported_hits": warm_hits,
                    "reported_misses": warm_misses,
                    "reported_interpreter_calls": warm_res_calls,
                },
                "memory": {
                    "tracemalloc_current_bytes": current_mem,
                    "tracemalloc_peak_bytes": peak_mem,
                    "process": process_memory(),
                    "cache_snapshot": snap,
                },
            }
        finally:
            service.close()


def run_six_candidates_224(mode: str) -> dict:
    candidates = build_candidates()
    with TemporaryDirectory() as tmp:
        repo, _ = setup_repo(Path(tmp), 224)
        service = RecommendationService(
            repo,
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        )
        try:
            _, p0, pref0, o0 = candidates[0]
            prewarm_embeddings(service, p0, pref0, o0)
            per_candidate = []
            total_interpret = 0
            total_role = 0
            for name, profile, prefs, opts in candidates:
                with count_interpreter_calls() as step_calls:
                    res = service.recommend(profile, prefs, opts)
                assert res.status == "success", (name, res.status)
                total_interpret += step_calls["requirement_interpret"]
                total_role += step_calls["role_interpret"]
                per_candidate.append(
                    {
                        "candidate": name,
                        "language": opts.language,
                        "recommendation_total": res.seconds["recommendation_total"],
                        "job_interpretation": res.seconds.get("job_interpretation", 0.0),
                        "hybrid_rank": res.seconds.get("hybrid_rank", 0.0),
                        "measured_calls": step_calls,
                        "interpretation_cache": extract_interp_metrics(res),
                        "top_identities": [item.identity for item in res.recommendations[:3]],
                    }
                )
            return {
                "mode": mode,
                "pool_size": 224,
                "candidate_count": len(candidates),
                "total_requirement_interpret_calls": total_interpret,
                "total_role_interpret_calls": total_role,
                "total_duration": sum(row["recommendation_total"] for row in per_candidate),
                "median_duration": statistics.median(
                    row["recommendation_total"] for row in per_candidate
                ),
                "candidates": per_candidate,
            }
        finally:
            service.close()


def run_equivalence_suite(service: RecommendationService) -> dict:
    candidates = build_candidates()
    policies = ("legacy", "coverage_adjusted", "evidence_aware", "evidence_grouped")
    cases = {}
    for idx in (0, 2, 3, 5):
        name, profile, prefs, opts = candidates[idx]
        for policy in policies:
            for seniority_filter in ((), ("junior", "mid", "senior")):
                updated_prefs = prefs.model_copy(
                    update={
                        "filters": prefs.filters.model_copy(
                            update={"seniority_levels": seniority_filter}
                        )
                    }
                )
                updated_opts = opts.model_copy(update={"ordering_policy": policy})
                res = service.recommend(profile, updated_prefs, updated_opts)
                assert res.status in ("success", "no_jobs_matching_filters"), res.status
                key = f"{name}|{policy}|sen={'_'.join(seniority_filter) or 'all'}"
                cases[key] = {
                    "status": res.status,
                    "pool": res.pool.model_dump(mode="json"),
                    "warnings": list(res.warnings),
                    "items": [item.model_dump(mode="json") for item in res.recommendations],
                    "skill_gaps": skill_gaps(res.recommendations),
                }
    return cases


def capture_equivalence_baseline() -> dict:
    with TemporaryDirectory() as tmp:
        repo, _ = setup_repo(Path(tmp), 24)
        service = RecommendationService(
            repo,
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        )
        try:
            return run_equivalence_suite(service)
        finally:
            service.close()


def verify_optimized_equivalence(baseline_cases: dict) -> dict:
    with TemporaryDirectory() as tmp:
        repo, _ = setup_repo(Path(tmp), 24)
        service = RecommendationService(
            repo,
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        )
        try:
            first = json.loads(json.dumps(run_equivalence_suite(service)))
            second = json.loads(json.dumps(run_equivalence_suite(service)))
            mismatches = []
            for key, expected in baseline_cases.items():
                if first.get(key) != expected:
                    mismatches.append(f"pass1:{key}")
                if second.get(key) != expected:
                    mismatches.append(f"pass2:{key}")
            if mismatches:
                raise AssertionError(f"Equivalence mismatch detected: {mismatches[:5]}")
            snap = service.resources.interpretation_cache.snapshot()
            return {
                "verified_cases": len(baseline_cases),
                "passes": 2,
                "mismatches": 0,
                "cache_entries_after": snap.entries,
            }
        finally:
            service.close()


def run_partial_invalidation() -> dict:
    candidates = build_candidates()
    _, profile, prefs, opts = candidates[0]
    with TemporaryDirectory() as tmp:
        repo, _ = setup_repo(Path(tmp), 224)
        service = RecommendationService(
            repo,
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        )
        try:
            prewarm_embeddings(service, profile, prefs, opts)
            cold = service.recommend(profile, prefs, opts)
            assert cold.interpretation_cache.misses == 224
            later = NOW + timedelta(minutes=5)
            repo.now = lambda: later
            edited = []
            for idx in range(1, 6):
                edited.append(build_listing(idx, later, suffix=" Updated Kubernetes requirement."))
            for idx in range(6, 11):
                edited.append(build_listing(idx, later, title_prefix="Lead "))
            for idx in range(11, 16):
                item = build_listing(idx, later)
                updated_meta = item.metadata.model_copy(update={"seniority": "Principal"})
                edited.append(item.model_copy(update={"metadata": updated_meta}))
            repo.upsert(edited)
            repo.observe(
                [StatusEntry(id=i, status="active", checked_at=later) for i in range(1, 16)]
            )
            with count_interpreter_calls() as step_calls:
                after = service.recommend(profile, prefs, opts)
            assert after.status == "success"
            return {
                "pool_size": 224,
                "edited_jobs": 15,
                "hits": after.interpretation_cache.hits,
                "misses": after.interpretation_cache.misses,
                "interpreter_calls": after.interpretation_cache.interpreter_calls,
                "measured_requirement_interpret_calls": step_calls["requirement_interpret"],
                "recommendation_total": after.seconds["recommendation_total"],
                "job_interpretation": after.seconds.get("job_interpretation", 0.0),
            }
        finally:
            service.close()


def run_concurrent_waves() -> dict:
    candidates = build_candidates()
    with TemporaryDirectory() as tmp:
        repo, _ = setup_repo(Path(tmp), 224)
        service = RecommendationService(
            repo,
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        )
        try:
            _, p0, pref0, o0 = candidates[0]
            prewarm_embeddings(service, p0, pref0, o0)
            sequential_refs = {}
            for name, profile, prefs, opts in candidates[:4]:
                res = service.recommend(profile, prefs, opts)
                sequential_refs[name] = [
                    (item.identity, item.rank, item.relative_score) for item in res.recommendations
                ]

            async def run_wave(wave_size: int):
                chosen = candidates[:wave_size]
                start = perf_counter()
                results = await asyncio.gather(
                    *(
                        service.recommend_async(profile, prefs, opts)
                        for _, profile, prefs, opts in chosen
                    )
                )
                wall = perf_counter() - start
                isolated = all(
                    [
                        (item.identity, item.rank, item.relative_score)
                        for item in res.recommendations
                    ]
                    == sequential_refs[name]
                    for (name, _, _, _), res in zip(chosen, results, strict=True)
                )
                return {
                    "wave_size": wave_size,
                    "wall_seconds": wall,
                    "isolated_matches_sequential": isolated,
                    "per_request_totals": [
                        res.seconds["recommendation_total"] for res in results
                    ],
                    "hits": [res.interpretation_cache.hits for res in results],
                    "misses": [res.interpretation_cache.misses for res in results],
                    "process_memory": process_memory(),
                }

            return {
                f"wave_{size}": asyncio.run(run_wave(size))
                for size in (1, 2, 4)
            }
        finally:
            service.close()


def run_eviction_bound_test() -> dict:
    candidates = build_candidates()
    _, profile, prefs, opts = candidates[0]
    with TemporaryDirectory() as tmp:
        repo, _ = setup_repo(Path(tmp), 1200)
        tracemalloc.start()
        service = RecommendationService(
            repo,
            config=RecommendationConfig(pool_budget=500, default_top_k=10),
            resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        )
        try:
            providers = ("jobicy",)
            for country_slice, age in ((1, None), (2, 14), (3, 7), (4, 3)):
                local_prefs = prefs.model_copy(
                    update={
                        "filters": SearchFilters(
                            remote_only=(country_slice % 2 == 0),
                            max_age_days=age,
                            providers=providers,
                            max_results=10,
                        )
                    }
                )
                service.recommend(profile, local_prefs, opts)
            ranker = service.resources.ranker("en", {
                "tfidf_initializations": 0,
                "tfidf_fits": 0,
                "encoder_initializations": 0,
                "e5_initializations": 0,
            }, {}, {})
            all_jobs = tuple(
                item.listing.job for item in repo.list_jobs(1200, fresh_active=True)
            )
            metrics = service.recommend(profile, prefs, opts).interpretation_cache
            before_direct = service.resources.interpretation_cache.snapshot()
            for start_idx in range(0, len(all_jobs), 500):
                chunk = all_jobs[start_idx : start_idx + 500]
                ranker.build_index(chunk)
            after_direct = service.resources.interpretation_cache.snapshot()
            current_mem, peak_mem = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            return {
                "distinct_jobs": len(all_jobs),
                "before_direct_entries": before_direct.entries,
                "after_direct_entries": after_direct.entries,
                "max_entries": after_direct.max_entries,
                "payload_bytes": after_direct.payload_bytes,
                "max_bytes": after_direct.max_bytes,
                "total_evictions": after_direct.total_evictions,
                "last_service_hits": metrics.hits,
                "tracemalloc_current_bytes": current_mem,
                "tracemalloc_peak_bytes": peak_mem,
                "process_memory": process_memory(),
            }
        finally:
            service.close()


def run_e5_smoke() -> dict:
    candidates = build_candidates()
    with TemporaryDirectory() as tmp:
        repo, _ = setup_repo(Path(tmp), 12)
        cold_service = RecommendationService(
            repo,
            resources=ModelResources(repo),
        )
        cached_service = RecommendationService(
            repo,
            resources=ModelResources(repo),
        )
        try:
            records = []
            for idx in (0, 2, 3, 5):
                name, profile, prefs, opts = candidates[idx]
                cold_service.resources.reset()
                ref = cold_service.recommend(profile, prefs, opts)
                assert ref.status == "success", (name, ref.status)
                res_warm = cached_service.recommend(profile, prefs, opts)
                assert res_warm.status == "success", (name, res_warm.status)
                ref_items = [item.model_dump(mode="json") for item in ref.recommendations]
                warm_items = [item.model_dump(mode="json") for item in res_warm.recommendations]
                assert ref_items == warm_items, f"E5 mismatch for {name}"
                assert skill_gaps(ref.recommendations) == skill_gaps(res_warm.recommendations)
                records.append(
                    {
                        "candidate": name,
                        "backend": res_warm.model_ids.get("backend"),
                        "semantic_id": res_warm.model_ids.get("semantic"),
                        "revision": res_warm.model_ids.get("revision"),
                        "ref_total_seconds": ref.seconds["recommendation_total"],
                        "cached_total_seconds": res_warm.seconds["recommendation_total"],
                        "cached_hits": res_warm.interpretation_cache.hits,
                        "cached_misses": res_warm.interpretation_cache.misses,
                        "cached_interpreter_calls": res_warm.interpretation_cache.interpreter_calls,
                        "top_identities": [item.identity for item in res_warm.recommendations[:3]],
                        "exact_equivalence": True,
                    }
                )
            repeat = cached_service.recommend(candidates[0][1], candidates[0][2], candidates[0][3])
            assert repeat.interpretation_cache.hits == 12
            assert repeat.interpretation_cache.interpreter_calls == 0
            return {
                "pool_size": 12,
                "records": records,
                "repeat_first_candidate_hits": repeat.interpretation_cache.hits,
                "repeat_first_candidate_calls": repeat.interpretation_cache.interpreter_calls,
                "cache_snapshot": cached_service.resources.interpretation_cache.snapshot().__dict__,
            }
        finally:
            cold_service.close()
            cached_service.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("baseline", "optimized", "e5-smoke"), required=True)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.mode == "baseline":
        scales = {
            str(size): run_pool_benchmark(size, mode="baseline", repeats=12 if size == 224 else 5)
            for size in (20, 100, 224, 500)
        }
        six = run_six_candidates_224("baseline")
        eq = capture_equivalence_baseline()
        payload = {"generated_at": datetime.now(UTC).isoformat(), "scales": scales, "six_224": six}
        (OUT / "baseline.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        (OUT / "baseline_equivalence.json").write_text(json.dumps(eq, indent=2), encoding="utf-8")
        summary_out = {"mode": "baseline", "six_calls": six["total_requirement_interpret_calls"]}
        print(json.dumps(summary_out))
        return 0
    if args.mode == "optimized":
        scales = {
            str(size): run_pool_benchmark(size, mode="optimized", repeats=12 if size == 224 else 5)
            for size in (20, 100, 224, 500)
        }
        six = run_six_candidates_224("optimized")
        baseline_eq = json.loads((OUT / "baseline_equivalence.json").read_text(encoding="utf-8"))
        eq_result = verify_optimized_equivalence(baseline_eq)
        partial = run_partial_invalidation()
        waves = run_concurrent_waves()
        eviction = run_eviction_bound_test()
        payload = {
            "generated_at": datetime.now(UTC).isoformat(),
            "scales": scales,
            "six_224": six,
            "equivalence": eq_result,
            "partial_invalidation": partial,
            "concurrent_waves": waves,
            "eviction_bounds": eviction,
        }
        (OUT / "optimized.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {
                    "mode": "optimized",
                    "six_calls": six["total_requirement_interpret_calls"],
                    "eq_mismatches": eq_result["mismatches"],
                    "partial_hits": partial["hits"],
                    "evictions": eviction["total_evictions"],
                }
            )
        )
        return 0
    e5 = run_e5_smoke()
    (OUT / "e5_smoke.json").write_text(json.dumps(e5, indent=2), encoding="utf-8")
    print(json.dumps({"mode": "e5-smoke", "records": len(e5["records"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
