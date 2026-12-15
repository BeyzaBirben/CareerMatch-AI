import csv
import hashlib
import json
from datetime import UTC, datetime, timedelta
from io import BytesIO, StringIO
from zipfile import ZipFile

import pytest

from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.hybrid.models import Requirement
from careermatch.matching.hybrid.requirements import RequirementInterpreter
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.services import CandidateService, ModelResources, RecommendationService
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.ui import archive, report
from careermatch.ui.diagnostics import build_report, recommendation, skill_gaps
from careermatch.ui.report import download
from careermatch.ui.session import Workflow
from scripts.benchmark_storage import SyntheticBackend, listing
from scripts.recommendation_demo import demo_discovery, resume

pytestmark = pytest.mark.usefixtures("offline_provider_http")
NOW = datetime(2026, 12, 1, tzinfo=UTC)


@pytest.fixture
def service(tmp_path):
    repo = JobRepository(
        Database(StorageConfig(path=tmp_path / "isolated.sqlite3", mode="demo")), now=lambda: NOW
    )
    svc = RecommendationService(
        repo,
        resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        discovery=demo_discovery(repo.now),
    )
    svc.initialize_storage()
    try:
        yield svc
    finally:
        svc.close()


def candidate(language="en", years=None):
    content, name = resume(language)
    flow = Workflow(upload=(content, "PrivateOwner" + name))
    flow.analysis = CandidateService().analyze_resume(*flow.upload, language=language)
    flow.edit("accepted", ["Python", "SQL"])
    flow.edit("additional", ["Java"])
    flow.edit("excluded", ["Docker"])
    flow.edit("roles", ["Backend Developer"])
    flow.edit("years", years)
    flow.edit("country", "Türkiye")
    flow.confirm(language=language, default_k=10, demo=True)
    return flow


def run(service, language="en", years=None):
    flow = candidate(language, years)
    flow.result = service.recommend(flow.analysis.profile, flow.preferences, flow.options)
    flow.generated = service.repo.now()
    assert flow.result.status == "success"
    return flow


def unpack(data):
    with ZipFile(BytesIO(data)) as z:
        assert not z.testzip()
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["schema_version"] == "1.0"
        assert set(z.namelist()) == set(manifest["included"]) | {"manifest.json"}
        assert manifest["sha256"] == {
            n: hashlib.sha256(z.read(n)).hexdigest() for n in manifest["included"]
        }
        return {
            n: json.loads(z.read(n)) if n.endswith(".json") else z.read(n).decode()
            for n in z.namelist()
        }


@pytest.mark.parametrize(("language", "years"), [("en", None), ("tr", 0)])
def test_snapshot_and_scores(service, language, years):
    flow = run(service, language, years)
    files = unpack(download(flow, "test", service, "../01_Backend_" + language)())
    assert set(files) == {
        "manifest.json",
        "summary.md",
        "recommendations.json",
        "recommendations.csv",
        "diagnostics.json",
        "system_status.json",
        "candidate_analysis.json",
        "preferences.json",
        "skill_gaps.json",
    }
    m = files["manifest.json"]
    assert m["matching_profile"] == "legacy" and m["freshness"] == "current"
    assert m["report_id"] == "01_Backend_" + language
    assert datetime.fromisoformat(m["ranking_snapshot_at"]) == NOW
    assert datetime.fromisoformat(m["generated_at"]).utcoffset() == timedelta(0)
    prefs = files["preferences.json"]
    assert prefs["years_experience"] == years
    assert prefs["seniority_levels"] == []
    assert "country" not in prefs and "city" not in prefs and prefs["language"] == language
    c = files["candidate_analysis.json"]
    assert c["accepted"] == ["Python", "SQL"] and c["additional_confirmed"] == ["Java"]
    assert c["excluded"] == ["Docker"]
    assert set(c["mentions"]) == {"positive", "learning", "ambiguous", "negated"}
    assert all(set(m) == {"skill_id", "category", "name"} for m in c["mentions"]["positive"])
    assert c["selected_roles"] == prefs["selected_roles"] == ["Backend Developer"]
    rows = files["recommendations.json"]
    table = list(csv.DictReader(StringIO(files["recommendations.csv"])))
    for job, row, line in zip(flow.result.recommendations, rows, table, strict=True):
        assert row["identity"] == job.identity == line["identity"]
        assert row["relative_score"] == job.relative_score == float(line["relative_score"])
        assert row["components"] == job.components.model_dump()
        assert row["quality"] == job.quality.model_dump()
        assert row["retrieval"] == job.retrieval.model_dump(mode="json")
        assert row["explanation"] == job.explanation
        assert row["recognized_role"] == job.role_evidence.display_name
        assert row["role_evidence"]["role_id"] == job.role_evidence.role_id
        assert row["role_evidence"]["status"] == job.role_evidence.status
        assert row["seniority"]["status"] == job.seniority.status
        assert row["seniority_compatibility"] == "unrestricted"
        assert row["role_code"] in job.reason_codes
        assert row["model_ids"] == flow.result.model_ids
    assert rows[0]["quality"]["configured_weights"] != rows[0]["quality"]["effective_weights"]
    if language == "tr":
        assert "ş" in rows[0]["explanation"]
    d = files["diagnostics.json"]
    assert d["cache"]["hit_rate"] == 0 and d["sync"]["attempts"] == 4
    assert d["seconds"]["recommendation_total"] == flow.result.seconds["recommendation_total"]
    assert d["ranked"] == 3 and d["pool"]["stored"] == 6
    assert d["pool"]["seniority_unknown"] == 3
    assert d["pool"]["seniority_excluded"] == 0
    system = files["system_status.json"]
    assert system["storage"]["availability"]["closed"] == 1 and system["encoder_initialized"]
    assert not system["permissions"]["lever"]["display"]
    assert system["storage"]["sync_state"]["successful"]
    assert not system["e5_initialized"]


def test_no_recomputation_or_candidate_data(service, monkeypatch, tmp_path):
    flow = run(service)
    result = flow.result
    flow.analysis = flow.analysis.model_copy(
        update={"message": "Jane Private", "warnings": ("a@private.test",)}
    )
    result.seconds["private_timer"] = 0.1
    result.model_ids["private_path"] = "C:\\Users\\Jane"
    flow.edits["token"] = "private_credential"
    before = result.model_copy(deep=True)

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected pipeline operation")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(CandidateService, "analyze_resume", forbidden)
    monkeypatch.setattr(service, "recommend", forbidden)
    monkeypatch.setattr(HybridRanker, "interpret_job_role", forbidden)
    monkeypatch.setattr(RequirementInterpreter, "interpret", forbidden)
    monkeypatch.setattr(service, "_sync", forbidden)
    monkeypatch.setattr(service.resources, "ranker", forbidden)
    monkeypatch.setattr(type(service.resources._encoder), "encode_jobs", forbidden)
    monkeypatch.setattr(type(service.resources._encoder), "encode_candidate", forbidden)
    generate = download(flow, "test", service, "repeat")
    for _ in range(2):
        files = unpack(generate())
        text = json.dumps(files, ensure_ascii=False)
        for marker in (
            "PrivateOwner",
            "Jane",
            "@private",
            "private_timer",
            "private_credential",
            "Fictional backend",
            "clean_text",
            "matched_expression",
            "private_path",
            "Requirements: Python",
            "isolated.sqlite3",
            "embedding_vector",
            "profile_id",
        ):
            assert marker not in text
    assert result == before and result is flow.result
    assert not list(tmp_path.rglob("*.zip"))


def test_consent_and_source_policy(service):
    flow = run(service)
    files = unpack(download(flow, "test", service, "sample", geo=True, descriptions=True)())
    assert files["preferences.json"]["country"] == "Türkiye"
    assert files["job_descriptions.json"][0]["description"]
    flow.invalidate()
    files = unpack(download(flow, "live", None, "local", descriptions=True)())
    assert "job_descriptions.json" not in files
    assert (
        files["manifest.json"]["omitted"]["job_descriptions.json"] == "no_redistribution_permission"
    )


@pytest.mark.parametrize(
    "value", ["=1+2", " +123", "-4", "@call", "\t1", "\r1", "\n1", "  ＝foo", "\ufeff=1"]
)
def test_csv_formula_protection(service, value):
    item = (
        run(service)
        .result.recommendations[0]
        .model_copy(
            update={
                "title": value,
                "employer": 'A, "Şirket"',
                "url": "https://jobicy.com/jobs/1?token=private",
            }
        )
    )
    row = recommendation(item, {})
    assert row["url"] is None and row["title"] == value
    line = next(csv.DictReader(StringIO(archive.comparison([row]), newline="")))
    assert line["title"] == "'" + value and line["employer"] == item.employer


def test_alternative_frequencies(service):
    row = run(service).result.recommendations[0]
    unit = Requirement(category="required", skills=("Python", "Java"), source="description")
    row = row.model_copy(
        update={
            "requirements": row.requirements.model_copy(update={"units": (unit,)}),
            "skills": row.skills.model_copy(
                update={"matched_required": ("Python",), "satisfied_alternatives": ("Python",)}
            ),
        }
    )
    gaps = skill_gaps([row])
    assert gaps["alternative_groups"][0]["skills"] == unit.skills
    assert gaps["frequencies"]["matched_required"] == {
        "Python / Java": {"numerator": 1, "denominator": 1}
    }


@pytest.mark.parametrize("kind", ["empty", "model_failure", "exception"])
def test_partial_request(service, kind, monkeypatch):
    flow = candidate()
    if kind == "exception":
        flow.request_failed = True
    elif kind == "empty":
        flow.result = service.recommend(flow.analysis.profile, flow.preferences)
    else:

        def fail(*args):
            raise ValueError("secret")

        monkeypatch.setattr(service.resources, "ranker", fail)
        flow.result = service.recommend(flow.analysis.profile, flow.preferences, flow.options)
    files = unpack(download(flow, "test", service, "partial")())
    assert files["recommendations.json"] == []
    assert files["skill_gaps.json"]["assessable"] == 0
    assert files["manifest.json"]["freshness"] == "no_recommendations"
    d = files["diagnostics.json"]
    assert d["ranking"] == ("empty" if kind == "empty" else "failed")
    assert d["cache"]["hit_rate"] is None and d["seconds"]["hybrid_rank"] is None
    assert "secret" not in str(files)


def test_scanned_pdf_without_service(pdf_factory):
    flow = Workflow(upload=(pdf_factory(image_only=True), "PrivateOwner.pdf"))
    flow.analysis = CandidateService().analyze_resume(*flow.upload)
    files = unpack(download(flow, "live", None, "scan")())
    candidate = files["candidate_analysis.json"]
    assert candidate["format"] == "pdf" and candidate["status"] == "insufficient_resume_text"
    assert "OCR_REQUIRED" in candidate["warning_codes"] and "PrivateOwner" not in str(files)
    assert files["diagnostics.json"]["ranking"] == "not_executed"
    assert files["system_status.json"]["storage"] is None


@pytest.mark.parametrize(
    "change",
    ["expiry", "closed", "revoked", "replaced", "cleared", "preferences", "request", "expired"],
)
def test_deferred_rechecks(change, service, monkeypatch):
    flow = run(service)
    generate = download(flow, "test", service, "prior")
    item = flow.result.recommendations[0]
    if change == "expiry":
        monkeypatch.setattr(service.repo, "now", lambda: item.fresh_until)
    elif change == "closed":
        t = NOW + timedelta(seconds=1)
        monkeypatch.setattr(service.repo, "now", lambda: t)
        service.repo.observe(
            [StatusEntry(id=int(item.identity.split(":")[1]), status="closed", checked_at=t)]
        )
    elif change == "revoked":
        service.repo.revoke_and_purge("jobicy")
    elif change == "replaced":
        flow.replace(resume("tr"))
    elif change == "cleared":
        flow.replace()
    elif change == "preferences":
        flow.edit("years", 4)
    elif change == "request":
        flow.invalidate()
    else:
        flow.expired = True
    with pytest.raises(ValueError):
        generate()


def test_two_sessions_and_size_bound(service, monkeypatch):
    one, two = run(service), run(service, "tr", 3)
    first = download(one, "test", service, "first")
    second = download(two, "test", service, "second")
    one.replace()
    with pytest.raises(ValueError):
        first()
    files = unpack(second())
    assert files["manifest.json"]["report_id"] == "second"
    assert files["preferences.json"]["years_experience"] == 3
    monkeypatch.setattr(archive, "MAX_BYTES", 500)
    with pytest.raises(ValueError, match="size limit"):
        second()


def test_mismatched_source_denied(service):
    flow = run(service)
    with pytest.raises(ValueError):
        build_report(flow, "live", service)


def test_invalidation_during_serialization(service, monkeypatch):
    flow = run(service)
    original = report.archive

    def expire(*args):
        data = original(*args)
        monkeypatch.setattr(service.repo, "now", lambda: flow.result.recommendations[0].fresh_until)
        return data

    monkeypatch.setattr(report, "archive", expire)
    with pytest.raises(ValueError, match="Expired"):
        download(flow, "test", service, "boundary")()


def test_failed_analysis_is_distinct_from_a_scanned_document():
    flow = Workflow(upload=(b"private", "private.docx"), analysis_failed=True)
    files = unpack(download(flow, "live", None, "failure")())
    assert files["candidate_analysis.json"]["parsing"] == "unavailable"
    assert files["candidate_analysis.json"]["status"] == "internal_error"
    assert files["diagnostics.json"]["seconds"]["recommendation_total"] is None
    assert files["manifest.json"]["ranking_snapshot_at"] is None


def test_positive_learning_negation_and_ambiguous_evidence():
    flow = candidate()
    ext = flow.analysis.extraction
    statuses = ("positive", "learning", "negated", "ambiguous")
    mentions = tuple(
        ext.mentions[0].model_copy(
            update={
                "status": type(ext.mentions[0].status)(status),
                "matched_expression": "HiddenCandidate",
            }
        )
        for status in statuses
    )
    flow.analysis = flow.analysis.model_copy(
        update={
            "extraction": ext.model_copy(update={"mentions": mentions}),
            "warnings": ("THIRD_PARTY_PRIVATE_VALUE",),
        }
    )
    data = unpack(download(flow, "test", None, "mentions")())
    assert "HiddenCandidate" not in str(data) and "THIRD_PARTY_PRIVATE_VALUE" not in str(data)
    for status in statuses:
        assert len(data["candidate_analysis.json"]["mentions"][status]) == 1


def test_warm_cache_and_retrieval_only(service):
    run(service)
    flow = run(service)
    data = unpack(download(flow, "test", service, "warm")())
    assert data["diagnostics.json"]["cache"]["hit_rate"] == 1
    assert data["diagnostics.json"]["counts"]["encoder_initializations"] == 0
    row = data["recommendations.json"][-1]
    assert row["evidence"]["ranking_basis"] == "retrieval_only"
    assert row["requirements"]["minimum_years"] is None
    assert row["components"]["skills"] is None
    assert row["quality"]["available_weight"] == 0.5


def test_bilingual_requirement_snapshot_exports_structured_evidence(service):
    description = (
        "Requirements:\n- Python or JavaScript.\n"
        "Minimum 3 years of professional experience.\n"
        "Two years working with React.\n"
        "Tercihen 4 yıl deneyim.\n"
        "Internal synthetic excerpt EXCERPT_SENTINEL."
    )
    service.repo.upsert([listing(71, NOW, description)])
    service.repo.observe([StatusEntry(id=71, status="active", checked_at=NOW)])
    flow = candidate("tr", 2)
    flow.options = flow.options.model_copy(update={"mode": "local"})
    flow.result = service.recommend(flow.analysis.profile, flow.preferences, flow.options)
    flow.generated = NOW
    assert flow.result.status == "success"
    files = unpack(download(flow, "test", service, "requirement-evidence")())
    row = files["recommendations.json"][0]
    evidence = row["requirements"]
    assert evidence["interpretation_version"]
    assert evidence["minimum_years"] == 3
    assert evidence["technology_tenure_assessable"] is False
    assert row["components"]["experience"] == pytest.approx(2 / 3)
    assert {
        (entry["scope"], entry["kind"], entry["minimum_years"]) for entry in evidence["experience"]
    } == {
        ("general", "mandatory", 3),
        ("specific", "mandatory", 2),
        ("general", "preferred", 4),
    }
    assert all(
        set(entry)
        == {"scope", "kind", "minimum_years", "maximum_years", "unit", "skills", "source"}
        for entry in evidence["experience"]
    )
    assert not any("JavaScript" in group for group in row["skills"]["missing_required"])
    per_job = files["skill_gaps.json"]["frequencies"]["matched_required"]
    assert per_job == {"Python / JavaScript": {"numerator": 1, "denominator": 1}}
    assert "EXCERPT_SENTINEL" not in json.dumps(files)


def test_ordering_policy_and_qualification_evidence_export_without_recomputation(
    service, monkeypatch
):
    service.repo.upsert(
        [
            listing(72, NOW, "Responsibilities: build backend web services for remote clients."),
            listing(
                73,
                NOW,
                "Requirements:\n- Python and SQL.\n- Minimum 4 years of professional experience.",
            ),
        ]
    )
    service.repo.observe(
        [
            StatusEntry(id=72, status="active", checked_at=NOW),
            StatusEntry(id=73, status="active", checked_at=NOW),
        ]
    )
    flow = candidate("en", 2)
    flow.options = flow.options.model_copy(
        update={"mode": "local", "ordering_policy": "evidence_aware"}
    )
    flow.result = service.recommend(flow.analysis.profile, flow.preferences, flow.options)
    flow.generated = NOW
    assert flow.result.status == "success"

    def forbidden(*args, **kwargs):
        pytest.fail("Export triggered inference or ranking")

    monkeypatch.setattr(service, "recommend", forbidden)
    monkeypatch.setattr(RequirementInterpreter, "interpret", forbidden)
    monkeypatch.setattr(type(service.resources._encoder), "encode_jobs", forbidden)

    payload = download(flow, "test", service, "ordering-policy")()
    files = unpack(payload)
    assert files["manifest.json"]["ordering_policy"] == "evidence_aware"
    assert files["preferences.json"]["ordering_policy"] == "evidence_aware"
    assert files["diagnostics.json"]["ordering_policy"] == "evidence_aware"
    assert "ordering_policy" in files["diagnostics.json"]["seconds"]
    assert any(
        row["ordering_policy"] == "evidence_aware"
        and row["ordering_policy_version"] == "evidence_aware_v1"
        and row["ordering_policy_parameters"] == {"prior": 0.5, "shrinkage": 0.3}
        and row["legacy_rank"] is not None
        and row["qualification_evidence"]["tier"] in (
            "structured_qualification_evidence",
            "text_and_role_only",
            "retrieval_only",
        )
        for row in files["recommendations.json"]
    )
    with ZipFile(BytesIO(payload)) as raw_zip:
        csv_rows = list(
            csv.DictReader(
                StringIO(raw_zip.read("recommendations.csv").decode("utf-8"), newline="")
            )
        )
    assert len(csv_rows) == len(flow.result.recommendations)
    assert all(row["ordering_policy"] == "evidence_aware" for row in csv_rows)


def test_interpretation_cache_diagnostics_and_zero_lookup_safety(service, monkeypatch):
    not_exec = Workflow()
    d_idle = build_report(not_exec, "test", service)[1]["diagnostics.json"]
    assert d_idle["interpretation_cache"]["hit_rate"] is None
    assert d_idle["interpretation_cache"]["hits"] is None

    flow = run(service, "en", 2)
    assert flow.result.interpretation_cache.misses == 3
    warm_flow = run(service, "en", 2)
    assert warm_flow.result.interpretation_cache.hits == 3
    assert warm_flow.result.interpretation_cache.misses == 0
    assert warm_flow.result.interpretation_cache.interpreter_calls == 0

    def forbidden(*args, **kwargs):
        pytest.fail("Report download must not trigger interpretation or ranking")

    monkeypatch.setattr(service, "recommend", forbidden)
    monkeypatch.setattr(RequirementInterpreter, "interpret", forbidden)
    monkeypatch.setattr(type(service.resources._encoder), "encode_jobs", forbidden)

    files = unpack(download(warm_flow, "test", service, "cache-export")())
    diag = files["diagnostics.json"]
    icache = diag["interpretation_cache"]
    assert icache["hits"] == 3 and icache["misses"] == 0 and icache["hit_rate"] == 1.0
    assert icache["interpreter_calls"] == 0
    assert icache["cache_version"] == "job-interp-cache-v1"
    sys_ic = files["system_status.json"]["interpretation_cache"]
    assert sys_ic["scope"] == "process_local_shared_read_time"
    assert sys_ic["entries"] >= 3 and sys_ic["payload_bytes"] > 0
    assert "Interpretation cache hits / misses / calls" in files["summary.md"]
    assert "PrivateOwner" not in json.dumps(files)
