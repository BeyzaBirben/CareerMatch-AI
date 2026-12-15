from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from careermatch.providers.jobicy.models import StatusEntry
from careermatch.services import ModelResources, RecommendationService
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.ui.app import PAGES
from careermatch.ui.i18n import translator
from careermatch.ui.resources import current_snapshot, ranking_service
from careermatch.ui.results import gaps, number, original_url
from scripts.benchmark_storage import SyntheticBackend, listing
from scripts.recommendation_demo import resume

APP = Path(__file__).resolve().parents[2] / "app.py"
pytestmark = pytest.mark.usefixtures("offline_provider_http")


@pytest.fixture(autouse=True)
def private_live_storage(tmp_path, monkeypatch):
    import careermatch.ui.results as views

    repo = JobRepository(Database(StorageConfig(path=tmp_path / "local.sqlite3")))
    local = RecommendationService(repo)
    monkeypatch.setattr(
        views,
        "ranking_service",
        lambda source: local if source == "live" else ranking_service(source),
    )
    yield local
    local.close()


def app():
    return AppTest.from_file(str(APP), default_timeout=30).run()


def page(at, name):
    at.radio[0].set_value(name).run()
    assert not at.exception


def click(at, label):
    next(w for w in at.button if w.label == label).click().run()
    assert not at.exception


def upload(at, language="en", text=None):
    content, name = resume(language, text)
    mime = (
        "application/pdf"
        if name.endswith(".pdf")
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    at.file_uploader[0].set_value((name, content, mime)).run()


def prepare(at):
    at.selectbox(key="source_0").set_value("test").run()
    page(at, "resume")
    upload(at)
    click(at, "Analyze resume")
    page(at, "profile")
    at.multiselect[0].set_value(["Python", "FastAPI", "SQL"]).run()
    page(at, "preferences")
    at.multiselect[0].set_value(["Backend Developer"]).run()
    at.text_input[0].set_value("Türkiye").run()
    click(at, "Confirm preferences")
    page(at, "matches")


@pytest.mark.parametrize("language", ["en", "tr"])
def test_navigation(language):
    at = app()
    at.selectbox(key="language").set_value(language).run()
    for name in PAGES:
        page(at, name)
        assert at.title[0].value == (
            "CareerMatch AI" if name == "overview" else translator(language)(name)
        )
    assert at.session_state.flow.result is None


@pytest.mark.parametrize("language", ["en", "tr"])
def test_real_upload_and_explicit_analysis(language):
    at = app()
    page(at, "resume")
    upload(at, language)
    assert at.session_state.flow.analysis is None
    click(at, "Analyze resume")
    profile = at.session_state.flow.analysis.profile
    assert "SQL" in profile.detected_skills and profile.confirmed_skills == ()
    page(at, "profile")
    assert at.multiselect[0].value == []
    at.multiselect[0].set_value(["SQL"]).run()
    at.selectbox(key="language").set_value("tr").run()
    assert at.multiselect[0].value == ["SQL"]
    page(at, "preferences")
    assert at.multiselect[0].value == [] and at.number_input[0].value is None
    assert not at.checkbox[-1].value
    click(at, "Tercihleri onayla")
    assert at.error
    page(at, "resume")
    assert at.session_state.flow.analysis.profile.profile_id == profile.profile_id
    at.file_uploader[0].set_value(("bad.pdf", b"invalid", "application/pdf")).run()
    assert at.session_state.flow.analysis is None
    click(at, "CV’yi analiz et")
    assert at.error


def test_source_and_language_in_same_browser_update():
    at = app()
    at.selectbox(key="language").set_value("tr")
    at.selectbox(key="source_0").set_value("demo").run()
    assert not at.exception
    assert at.session_state.mode == "demo"
    assert at.selectbox(key="source_1").value == "demo"
    assert at.title[0].value == translator("tr")("resume")


def test_generate_reuse_language_and_invalidation():
    at = app()
    prepare(at)
    click(at, "Generate matches")
    f = at.session_state.flow
    first = f.result
    assert first and first.recommendations and first.model_ids["backend"] == "demo"
    assert any(c.value == translator("en")("matches") for c in at.sidebar.caption)
    assert f.options.years_experience is None and first.pool.selected == 3
    assert any(e.label == "Relative ranking score" for e in at.metric)
    assert any("textual relevance" in w.value for w in at.warning)
    generation = f.generated
    page(at, "gaps")
    assert gaps(first.recommendations)[0] > 0
    at.selectbox(key="language").set_value("tr").run()
    assert at.session_state.page == "gaps"
    page(at, "matches")
    assert at.session_state.mode == "test"
    assert at.session_state.flow.generated == generation
    assert any(e.label == "Göreli sıralama puanı" for e in at.metric)
    click(at, "Eşleşmeleri oluştur")
    assert f.result.counts["encoder_initializations"] == 0 and f.result.cache.hits == 3
    assert f.result.sync.attempts == 0
    repo = ranking_service("test").repo
    latest = repo.now
    try:
        repo.now = lambda: latest() + timedelta(days=1)
        at.run()
        assert f.expired and not at.metric
    finally:
        repo.now = latest
    page(at, "preferences")
    at.text_input[0].set_value("Germany").run()
    assert f.result is None and f.preferences is None


def test_clear_only_one_session():
    a, b = app(), app()
    for at, token in ((a, "Saffron"), (b, "Quartz")):
        page(at, "resume")
        upload(at, text=f"{token} built services with Python and SQL.")
        click(at, "Analyze resume")
    a.session_state.flow.edit("seniority_levels", ["staff"])
    b.session_state.flow.edit("seniority_levels", ["junior"])
    click(a, "Clear candidate data")
    assert "seniority_levels" not in a.session_state.flow.edits
    assert b.session_state.flow.edits["seniority_levels"] == ["junior"]
    assert a.session_state.flow.upload is None and a.session_state.flow.analysis is None
    assert "Quartz" in b.session_state.flow.analysis.profile.clean_text
    assert "Saffron" not in b.session_state.flow.analysis.profile.clean_text


@pytest.mark.parametrize(
    "url",
    [
        "javascript:void(0)",
        "https://example.org/jobs/1",
        "https://jobicy.com.evil.test/jobs/1",
        "http://jobicy.com/jobs/1",
    ],
)
def test_links_and_unavailable_scores(url):
    assert original_url(url) is None
    assert original_url("https://jobicy.com/jobs/1-example")
    assert number(None, translator("tr")) == "Değerlendirilemedi"
    assert number(0, translator("en")) == "0.0000"


def test_pool_revocation_hides_entire_snapshot(tmp_path):
    at = app()
    prepare(at)
    click(at, "Generate matches")
    flow = at.session_state.flow
    service = RecommendationService(
        JobRepository(Database(StorageConfig(path=tmp_path / "empty.sqlite3", mode="demo")))
    )
    try:
        service.initialize_storage()
        service.repo.revoke_and_purge("jobicy")
        assert not current_snapshot(flow, service)
    finally:
        service.close()


def test_local_empty_pool_and_manual_retry(private_live_storage):
    at = app()
    page(at, "status")
    click(at, "Initialize local job storage")
    assert private_live_storage.resources._encoder is None
    page(at, "resume")
    upload(at)
    click(at, "Analyze resume")
    page(at, "preferences")
    at.multiselect[0].set_value(["Backend Developer"]).run()
    click(at, "Confirm preferences")
    page(at, "matches")
    assert at.session_state.flow.result is None
    click(at, "Generate matches")
    result = at.session_state.flow.result
    assert result.status == "empty_local_pool" and result.sync.attempts == 0
    assert any("local pool is empty" in w.value for w in at.warning)
    assert not at.metric and private_live_storage.resources._encoder is None
    page(at, "status")
    page(at, "matches")
    assert at.session_state.flow.result is result


def test_safe_results_and_error_recovery(monkeypatch):
    at = app()
    prepare(at)
    click(at, "Generate matches")
    flow = at.session_state.flow
    result = flow.result
    title = '<img src="https://invalid.example/pixel">'
    altered = result.recommendations[0].model_copy(update={"title": title, "employer": title})
    flow.result = result.model_copy(
        update={
            "pool": result.pool.model_copy(update={"omitted": 1}),
            "recommendations": (altered,),
        }
    )
    at.run()
    assert any("&lt;img" in node.value for node in at.get("html"))
    assert all(title not in node.value for node in at.get("html"))
    assert any(title in node.value for node in at.text)
    assert any("selected part" in node.value for node in at.warning)
    service = ranking_service("test")
    monkeypatch.setattr(
        service,
        "recommend",
        lambda *args: result.model_copy(update={"status": "pool_changed", "recommendations": ()}),
    )
    click(at, "Generate matches")
    assert any("pool changed" in w.value for w in at.warning)
    assert not at.metric

    def fail(*args):
        raise RuntimeError("private-diagnostic-marker")

    monkeypatch.setattr(service, "recommend", fail)
    click(at, "Generate matches")
    assert not flow.busy and flow.result is None
    assert at.error and "private-diagnostic-marker" not in at.error[0].value


def test_replacing_resume_invalidates_generated_results():
    at = app()
    prepare(at)
    click(at, "Generate matches")
    previous = at.session_state.flow
    assert previous.result.recommendations
    page(at, "resume")
    upload(at, "tr")
    current = at.session_state.flow
    assert current.generation > previous.generation
    assert current.result is current.analysis is current.preferences is None
    assert current.edits == {}


def rendered_summary(at):
    from lxml import html

    entries = {}
    for node in at.get("html"):
        if '<dl class="cm-summary">' in node.value:
            for pair in html.fromstring(node.value).xpath("//dl/div"):
                entries[pair.findtext("dt")] = int(pair.findtext("dd"))
    return entries


def test_candidate_metrics_categories_and_decisions():
    at = app()
    page(at, "resume")
    upload(at, text="Built Python and SQL services with Python. Learning Rust.")
    click(at, "Analyze resume")
    page(at, "profile")
    at.multiselect[0].set_value(["Python"]).run()
    at.multiselect[1].set_value(["SQL"]).run()
    at.multiselect[2].set_value(["Docker"]).run()
    counts = rendered_summary(at)
    assert counts == {
        "Detected skills": 2,
        "Accepted": 1,
        "Excluded": 1,
        "Additional confirmed": 1,
        "Learning": 1,
    }
    chart = next(n.value for n in at.get("html") if 'class="cm-bars"' in n.value)
    assert "Programming languages</span><strong>1" in chart
    assert "Databases</span><strong>1" in chart
    at.selectbox(key="language").set_value("tr").run()
    assert rendered_summary(at)["Kabul edilen"] == 1
    page(at, "preferences")
    at.multiselect[0].set_value(["Backend Developer"]).run()
    click(at, "Tercihleri onayla")
    preferences = at.session_state.flow.preferences
    assert preferences.accepted_detected_skills == ("Python",)
    assert preferences.excluded_skills == ("SQL",)
    assert preferences.additional_confirmed_skills == ("Docker",)
    at.text_input[0].set_value("Türkiye").run()
    assert any("eşleşmeleri yeniden oluştur" in msg.value for msg in at.info)


def test_navigation_uses_same_result_and_translates_demo(monkeypatch):
    at = app()
    prepare(at)
    click(at, "Generate matches")
    result = at.session_state.flow.result
    service = ranking_service("test")

    def unexpected(*args, **kwargs):
        pytest.fail("Navigation triggered recommendation or synchronization")

    monkeypatch.setattr(service, "recommend", unexpected)
    monkeypatch.setattr("careermatch.storage.sync.SyncCoordinator.run", unexpected)
    expected = [item.title for item in result.recommendations]
    assert all(
        "Synthetic demo" in line.value for line in at.text if "Synthetic Studio" in line.value
    )
    assert not at.get("link_button")
    page(at, "gaps")
    assert rendered_summary(at)["Assessable jobs"] == gaps(result.recommendations)[0]
    assert not any("Synthetic Studio" in node.value for node in at.text)
    page(at, "status")
    assert "Storage and availability" in [x.value for x in at.subheader]
    at.selectbox(key="language").set_value("tr").run()
    assert "Depo ve ilan durumu" in [x.value for x in at.subheader]
    assert "Storage and availability" not in [x.value for x in at.subheader]
    page(at, "matches")
    assert at.session_state.flow.result is result
    titles = [n.value for n in at.get("html") if "cm-job-title" in n.value and "<h3" in n.value]
    assert len(titles) == len(expected)
    assert all(title in markup for title, markup in zip(expected, titles, strict=True))
    assert any("Sentetik demo" in line.value for line in at.text)
    assert any("Simüle edilen açık ilan kontrolü" in line.value for line in at.caption)
    components = [n.value for n in at.get("html") if 'class="cm-bars"' in n.value]
    assert any("<strong>Değerlendirilemedi</strong></div>" in markup for markup in components)
    click(at, "Aday verilerini temizle")
    assert at.session_state.flow.result is None and not at.metric


def test_negative_semantic_value_and_alternative_group():
    at = app()
    prepare(at)
    click(at, "Generate matches")
    flow = at.session_state.flow
    item = flow.result.recommendations[0]
    updated = item.model_copy(
        update={
            "retrieval": item.retrieval.model_copy(update={"semantic": -0.123456789}),
            "skills": item.skills.model_copy(update={"missing_required": ("Python / Java",)}),
        }
    )
    flow.result = flow.result.model_copy(update={"recommendations": (updated,)})
    at.run()
    assert any(x.value == "-0.123456789" for x in at.text)
    page(at, "gaps")
    chart = "".join(node.value for node in at.get("html") if 'class="cm-bars"' in node.value)
    assert "Python / Java</span><strong>1 / 1" in chart


@pytest.mark.parametrize("language", ["tr", "en"])
def test_oversized_replacement_clears_only_its_session(language, monkeypatch):
    monkeypatch.setenv("CAREERMATCH_UPLOAD_LIMIT_MB", "1")
    left, right = app(), app()
    for session, marker in ((left, "VioletOwner"), (right, "AmberOwner")):
        page(session, "resume")
        upload(session, text=f"{marker} develops software with Python and SQL.")
        click(session, "Analyze resume")
    left.selectbox(key="language").set_value(language).run()
    assert any(translator(language)("limit", mb=1) in item.value for item in left.caption)
    left.file_uploader[0].set_value(("PrivateName.pdf", bytes(1048577), "application/pdf")).run()
    assert not left.exception
    flow = left.session_state.flow
    assert flow.upload is flow.analysis is flow.result is flow.preferences is None
    assert flow.edits == {}
    assert left.error and "PrivateName" not in left.error[0].value
    assert "AmberOwner" in right.session_state.flow.analysis.profile.clean_text


def test_invalid_operator_setting_hides_value(monkeypatch):
    token = "SyntheticSensitiveSetting"
    monkeypatch.setenv("CAREERMATCH_UPLOAD_LIMIT_MB", token)
    at = app()
    assert not at.exception and at.error
    assert "configuration" in at.error[0].value and token not in at.error[0].value


@pytest.mark.parametrize("language", ["en", "tr"])
def test_image_only_replacement_preserves_ocr_guidance(language, pdf_factory):
    at = app()
    prepare(at)
    click(at, "Generate matches")
    at.selectbox(key="language").set_value(language).run()
    page(at, "resume")
    at.file_uploader[0].set_value(("scan.pdf", pdf_factory(image_only=True), "application/pdf"))
    at.run()
    t = translator(language)
    click(at, t("analyze"))
    flow = at.session_state.flow
    assert flow.analysis.status == "insufficient_resume_text" and flow.analysis.profile is None
    assert "OCR_REQUIRED" in flow.analysis.warnings and flow.result is flow.preferences is None
    assert any(t("OCR_REQUIRED") in message.value for message in at.warning)
    assert any(t("replace_resume") == c.value for c in at.sidebar.caption)


@pytest.mark.parametrize("change", ["boundary", "closed", "revoked", "edited", "removed"])
def test_snapshot_checks_local_observations(change, tmp_path, monkeypatch):
    from careermatch.providers.jobicy.models import StatusEntry
    from careermatch.services import CandidateService, ModelResources
    from careermatch.ui.session import Workflow
    from scripts.benchmark_storage import SyntheticBackend, listing
    from scripts.recommendation_demo import demo_discovery

    repo = JobRepository(Database(StorageConfig(path=tmp_path / "isolated.sqlite3", mode="demo")))
    fixed = repo.now()
    monkeypatch.setattr(repo, "now", lambda: fixed)
    svc = RecommendationService(
        repo, resources=ModelResources(repo, demo_backend=SyntheticBackend()),
        discovery=demo_discovery(repo.now),
    )
    try:
        svc.initialize_storage()
        flow = Workflow(analysis=CandidateService().analyze_resume(*resume()))
        flow.edit("roles", ["Backend Developer"])
        flow.confirm(language="en", default_k=10, demo=True)
        flow.result = svc.recommend(flow.analysis.profile, flow.preferences, flow.options)
        row = flow.result.recommendations[0]
        job_id = int(row.identity.split(":")[1])
        assert current_snapshot(flow, svc)
        if change == "boundary":
            fixed = row.fresh_until - timedelta(microseconds=1)
            assert current_snapshot(flow, svc)
            fixed = row.fresh_until
        elif change == "closed":
            fixed += timedelta(seconds=1)
            repo.observe([StatusEntry(id=job_id, status="closed", checked_at=fixed)])
        elif change == "revoked":
            repo.revoke_and_purge("jobicy")
        elif change == "edited":
            fixed += timedelta(seconds=1)
            repo.upsert([listing(job_id, fixed, "Changed synthetic job text")])
        else:
            repo.delete_job(row.identity)
        assert not current_snapshot(flow, svc)
        assert flow.preferences.selected_roles and flow.analysis.profile
    finally:
        svc.close()


@pytest.mark.parametrize("code", [
    "INVALID_TRAINING_CORPUS", "INVALID_TFIDF_ARTIFACT", "INCOMPATIBLE_TFIDF_ARTIFACT",
])
def test_lexical_failure_recovery_message(code):
    at = app()
    prepare(at)
    click(at, "Generate matches")
    flow = at.session_state.flow
    flow.result = flow.result.model_copy(update={
        "status": "model_unavailable", "recommendations": (), "warnings": (code,),
    })
    at.run()
    assert any(translator("en")(code) == w.value for w in at.warning)
    at.selectbox(key="language").set_value("tr").run()
    assert any(translator("tr")(code) == w.value for w in at.warning)
    assert not at.metric


def test_seniority_preference_invalidates_results_and_is_session_local():
    left = app()
    prepare(left)
    click(left, "Generate matches")
    assert left.session_state.flow.result.recommendations
    assert any("Recognized job role · Backend Developer" in node.value for node in left.text)
    page(left, "preferences")
    widget = next(w for w in left.multiselect if w.label == "Seniority levels")
    widget.set_value(["senior"]).run()
    assert left.session_state.flow.result is None
    click(left, "Confirm preferences")
    assert left.session_state.flow.preferences.filters.seniority_levels == ("senior",)
    page(left, "matches")
    click(left, "Generate matches")
    assert left.session_state.flow.result.status == "no_jobs_matching_filters"
    assert any("seniority selection" in node.value.lower() for node in left.info)

    right = app()
    prepare(right)
    assert right.session_state.flow.preferences.filters.seniority_levels == ()
    assert left.session_state.flow.preferences.filters.seniority_levels == ("senior",)
    page(left, "resume")
    upload(left, language="tr")
    assert "seniority_levels" not in left.session_state.flow.edits
    assert left.session_state.flow.preferences is None
    assert right.session_state.flow.preferences.filters.seniority_levels == ()

@pytest.mark.parametrize("language", ["en", "tr"])
def test_match_details_show_resolved_and_unassessable_evidence(language, tmp_path, monkeypatch):
    import careermatch.ui.results as views

    now = datetime(2026, 12, 10, tzinfo=UTC)
    repo = JobRepository(
        Database(StorageConfig(path=tmp_path / "requirements.sqlite3", mode="demo")),
        now=lambda: now,
    )
    service = RecommendationService(
        repo, resources=ModelResources(repo, demo_backend=SyntheticBackend())
    )
    service.initialize_storage()
    monkeypatch.setattr(views, "ranking_service", lambda source: service)
    description = (
        "Requirements:\n- Python or JavaScript.\n"
        "Minimum 3 years of professional experience.\n"
        "Two years working with React.\n"
        "Tercihen 4 yıl deneyim."
    )
    repo.upsert([listing(71, now, description)])
    repo.observe([StatusEntry(id=71, status="active", checked_at=now)])
    try:
        at = app()
        prepare(at)
        at.selectbox(key="language").set_value(language).run()
        flow = at.session_state.flow
        flow.options = flow.options.model_copy(update={"mode": "local", "years_experience": 2.0})
        t = translator(language)
        click(at, t("generate"))
        rows = [node.value for node in at.text]
        assert any(t("requirement_experience_preferred") in row and "4" in row for row in rows)
        assert any(t("requirement_experience_specific") in row and "React" in row for row in rows)
        assert any(t("matched_required") in row and "Python / JavaScript" in row for row in rows)
        assert any(t("minimum") in row and "3" in row for row in rows)
        assert t("requirement_tenure_unknown") in [node.value for node in at.caption]
        page(at, "gaps")
        chart = "".join(node.value for node in at.get("html") if 'class="cm-bars"' in node.value)
        assert "Python / JavaScript</span><strong>1 / 1" in chart
    finally:
        service.close()


def test_ordering_policy_preference_invalidates_and_preserves_eight_pages(tmp_path, monkeypatch):
    import careermatch.ui.results as views

    now = datetime(2026, 12, 15, tzinfo=UTC)
    repo = JobRepository(
        Database(StorageConfig(path=tmp_path / "ordering.sqlite3", mode="demo")),
        now=lambda: now,
    )
    service = RecommendationService(
        repo, resources=ModelResources(repo, demo_backend=SyntheticBackend())
    )
    service.initialize_storage()
    monkeypatch.setattr(views, "ranking_service", lambda source: service)
    repo.upsert(
        [
            listing(81, now, "Join our backend engineering team building web services."),
            listing(
                82,
                now,
                "Requirements:\n- Python and SQL.\n- Minimum 4 years of experience.",
            ),
        ]
    )
    repo.observe(
        [
            StatusEntry(id=81, status="active", checked_at=now),
            StatusEntry(id=82, status="active", checked_at=now),
        ]
    )
    try:
        assert len(PAGES) == 8
        at = app()
        prepare(at)
        page(at, "preferences")
        policy_box = next(
            box for box in at.selectbox if box.label == translator("en")("ordering_policy")
        )
        assert policy_box.value == "legacy"
        at.number_input[0].set_value(2.0).run()
        policy_box = next(
            box for box in at.selectbox if box.label == translator("en")("ordering_policy")
        )
        policy_box.set_value("evidence_aware").run()
        assert at.session_state.flow.result is None
        click(at, "Confirm preferences")
        assert at.session_state.flow.options.ordering_policy == "evidence_aware"
        page(at, "matches")
        click(at, "Generate matches")
        rows = [node.value for node in at.text]
        captions = [node.value for node in at.caption]
        assert any(
            translator("en")("qualification_tier_structured_qualification_evidence") in row
            for row in rows
        )
        assert any(translator("en")("ordering_score_label") in cap for cap in captions)
        assert any(translator("en")("experience_shortfall_label") in cap for cap in captions)

        other = app()
        prepare(other)
        assert other.session_state.flow.options.ordering_policy == "legacy"
    finally:
        service.close()


@pytest.mark.parametrize("language", ["en", "tr"])
def test_ui_bilingual_interpretation_cache_status_and_candidate_clear_preserves_cache(language):
    at = app()
    prepare(at)
    at.selectbox(key="language").set_value(language).run()
    t = translator(language)
    click(at, t("generate"))
    first = at.session_state.flow.result
    assert first.interpretation_cache.requested == 3
    text_rows = [node.value for node in at.text]
    assert any(t("interp_hits") in row for row in text_rows)
    assert any(t("interp_misses") in row for row in text_rows)
    assert any(t("interp_calls") in row for row in text_rows)
    assert any(t("hits") in row for row in text_rows)
    page(at, "status")
    subheaders = [node.value for node in at.subheader]
    assert t("job_vectors") in subheaders
    assert t("job_interpretation_cache") in subheaders
    assert any(t("interp_entries") in node.value for node in at.text)
    service = ranking_service("test")
    before_entries = service.resources.interpretation_cache.snapshot().entries
    assert before_entries >= 3
    click(at, t("clear"))
    assert at.session_state.flow.analysis is None
    assert service.resources.interpretation_cache.snapshot().entries == before_entries
    assert len(PAGES) == 8
