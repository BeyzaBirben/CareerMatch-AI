import asyncio
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from importlib.metadata import PackageNotFoundError, version
from itertools import count
from threading import Barrier

import pytest

from careermatch.evaluation import experiment, freeze, holdout
from careermatch.evaluation.annotations import validate_annotations
from careermatch.evaluation.protocol import validate_dataset
from careermatch.evaluation.reference import FIXTURES, job, load, save
from careermatch.evaluation.study import diagnostics, evidence_contrast
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid.enhanced import catalogs
from careermatch.matching.hybrid.revised import VERSION, RevisedExtractor, RevisedInterpreter
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.providers.jobicy.config import load_jobicy_config
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.storage.sync import SyncCoordinator
from scripts import evaluate_model_quality as cli
from scripts.benchmark_storage import SyntheticBackend
from scripts.recommendation_demo import demo_discovery


def ranking():
    return dict(
        version="engineering",
        split="holdout",
        provenance="Software test only",
        jobs=[
            dict(
                id="gear",
                family="gear-family",
                text="Rebuild an ivory clockwork gear train.",
                language="en",
                title="Mechanic",
            )
        ],
        candidates=[
            dict(
                id="loom",
                family="loom-family",
                text="I examined a broken weaving shuttle.",
                language="en",
                years=None,
                role="backend_developer",
                grades={"gear": 1},
            )
        ],
    )


def labels():
    clause = "\U0001f9ed The copper gauge accepts SQL or Python."
    mentions = [
        dict(skill=skill, start=clause.index(skill), end=clause.index(skill) + len(skill))
        for skill in ("SQL", "Python")
    ]
    return dict(
        split="holdout",
        requirements=[
            dict(
                id="gauge",
                family="gauge-family",
                text=clause,
                language="en",
                groups=[dict(category="uncertain", mentions=mentions)],
            )
        ],
        roles=[
            dict(
                id="urn",
                family="urn-family",
                text="Porcelain urn glazer",
                primary=None,
                secondary=[],
                seniority=None,
                specialization=None,
            )
        ],
        experience=[
            dict(
                id="lyre",
                family="lyre-family",
                text="The lyre maker tunes its strings.",
                kind="unknown",
                minimum=None,
                maximum=None,
            )
        ],
    )


@pytest.mark.parametrize(
    "issue", "candidate_id job_id family exact near missing extra boolean split".split()
)
def test_ranking_isolation(issue):
    data = ranking()
    dev = load(FIXTURES / "development.json")["jobs"][0]
    if issue in ("candidate_id", "job_id"):
        rows = data["jobs" if issue == "job_id" else "candidates"]
        rows.append(dict(rows[0], text="A separate jade statuette."))
    elif issue == "family":
        data["jobs"][0]["family"] = dev["family"]
    elif issue in ("exact", "near"):
        data["jobs"][0]["text"] = dev["text"] + ("" if issue == "exact" else " addendum")
    elif issue == "split":
        data["split"] = "development"
    else:
        grades = data["candidates"][0]["grades"]
        if issue == "missing":
            grades.clear()
        elif issue == "extra":
            grades["extra"] = 0
        else:
            grades["gear"] = True
    with pytest.raises(ValueError):
        validate_dataset(data, "holdout")


@pytest.mark.parametrize(
    "issue",
    (
        "skill offset bool empty bounds and repeat conflict language category "
        "role_meta role secondary duplicate same years reversed lower unknown"
    ).split(),
)
def test_annotation_schema(issue):
    data = labels()
    req = data["requirements"][0]
    group = req["groups"][0]
    first = group["mentions"][0]
    role = data["roles"][0]
    years = data["experience"][0]
    if issue == "skill":
        first["skill"] = "Rust"
    elif issue == "offset":
        first["end"] += 1
    elif issue == "bool":
        first["start"] = True
    elif issue == "empty":
        first["end"] = first["start"]
    elif issue == "bounds":
        first["end"] = 1000
    elif issue == "and":
        req["text"] = req["text"].replace(" or ", " ve ")
    elif issue == "repeat":
        req["groups"].append(deepcopy(group))
    elif issue == "conflict":
        group["category"] = "required"
        req["text"] += " SQL"
        req["groups"].append(
            dict(
                category="preferred",
                mentions=[dict(skill="SQL", start=len(req["text"]) - 3, end=len(req["text"]))],
            )
        )
    elif issue == "language":
        req.pop("language")
    elif issue == "category":
        group["category"] = "invented"
    elif issue == "role_meta":
        role.pop("specialization")
    elif issue == "role":
        role["primary"] = "invented"
    elif issue == "secondary":
        role["secondary"] = ["invented"]
    elif issue == "duplicate":
        role.update(primary="backend_developer", secondary=["data_engineer", "data_engineer"])
    elif issue == "same":
        role.update(primary="backend_developer", secondary=["backend_developer"])
    elif issue == "years":
        years.update(kind="specific", minimum=False)
    elif issue == "reversed":
        years.update(kind="general", minimum=4, maximum=1)
    elif issue == "lower":
        years["kind"] = "specific"
    else:
        years["minimum"] = 1
    with pytest.raises(ValueError):
        validate_annotations(data, "holdout", VERSION)


@pytest.fixture
def engineering_run(tmp_path, monkeypatch):
    def runtime_version(package):
        try:
            return version(package)
        except PackageNotFoundError:
            if package not in {"torch", "transformers", "sentence-transformers", "safetensors"}:
                raise
            return "not-installed"

    monkeypatch.setattr(freeze, "version", runtime_version)
    encoder = SemanticEncoder(backend=SyntheticBackend())
    old = dict(freeze.original(), semantic=encoder.model_id)
    monkeypatch.setattr(freeze, "original", lambda: old)
    manifest = tmp_path / "engineering-manifest.json"
    comparison = tmp_path / "engineering-comparison.json"
    monkeypatch.setattr(freeze, "REVISION", manifest)
    monkeypatch.setattr(freeze, "COMPARISON", comparison)
    checks = dict.fromkeys(
        (
            "requirement_precision",
            "role_precision",
            "false_mandatory",
            "contact_stability",
            "recall",
            "gain_over_legacy",
            "retained_quality",
        ),
        True,
    )
    save(
        comparison,
        dict(
            state=freeze.state(),
            selected=VERSION,
            profiles={VERSION: {"ranking": old["development_metrics"]}},
            guardrails=checks,
        ),
    )
    freeze.freeze_revision()
    private = tmp_path / "private"
    save(private / "ranking.json", ranking())
    save(private / "annotations.json", labels())
    save(
        private / "review.json",
        dict(
            manifest_sha256=holdout.sha(manifest.read_bytes()),
            independent=True,
            blind_to_predictions=True,
            adjudicated=True,
            families_reviewed=True,
            reviewer_protocol="Engineering simulation only. No human review.",
            agreement="unmeasured",
        ),
    )
    baseline = TfidfBaseline().fit(load_evaluation_fixtures()[0])
    monkeypatch.setattr(experiment, "approved_resources", lambda: (baseline, encoder, 0.0, 0.0))
    return private, manifest, tmp_path / "engineering-result.json"


def test_engineering_only_complete_run(engineering_run, monkeypatch, capsys):
    private, manifest, output = engineering_run
    with monkeypatch.context() as m:
        m.setattr(
            experiment, "approved_resources", lambda: pytest.fail("Model loaded during preflight")
        )
        m.setattr(
            sys,
            "argv",
            [
                "quality",
                "validate-holdout",
                "--directory",
                str(private),
                "--manifest",
                str(manifest),
            ],
        )
        cli.main()
    assert json.loads(capsys.readouterr().out)["judgments"] == 1
    doc = holdout.score_private(private, manifest, output)
    assert holdout.Result.model_validate_json(output.read_bytes()) == doc
    assert doc.pairs == 1 and doc.profile == VERSION
    assert doc.semantic == SemanticEncoder(backend=SyntheticBackend()).model_id
    assert doc.input_sha256 == {
        name: holdout.sha((private / name).read_bytes()) for name in holdout.NAMES
    }
    assert doc.cases[0].orders == dict.fromkeys(holdout.METHODS, ["gear"])
    before = output.read_bytes()
    with pytest.raises(FileExistsError):
        holdout.score_private(private, manifest, output)
    assert before == output.read_bytes()


@pytest.mark.parametrize("issue", ["input", "schema", "order"])
def test_rejects_inconsistent_result(engineering_run, monkeypatch, issue):
    private, manifest, output = engineering_run
    evaluate = holdout.evaluate

    def changed(*args):
        run = evaluate(*args)
        if issue == "input":
            path = private / "review.json"
            path.write_bytes(path.read_bytes() + b" ")
        elif issue == "schema":
            del run["coverage_top10"]["legacy"]["skills"]
        else:
            run["cases"][0]["orders"]["D_legacy"] = []
        return run

    monkeypatch.setattr(holdout, "evaluate", changed)
    with pytest.raises(ValueError):
        holdout.score_private(private, manifest, output)
    assert not output.exists()


def test_review_declarations(engineering_run):
    private, manifest, _ = engineering_run
    path = private / "review.json"
    review = load(path)
    measured = dict(method="weighted kappa", value=0.4, annotators=2, judgments=3)
    holdout.Review.model_validate(dict(review, agreement=measured))
    for update in (
        {"independent": 1},
        {"adjudicated": False},
        {"agreement": True},
        {"agreement": dict(measured, annotators=1)},
        {"reviewer_protocol": " "},
        {"manifest_sha256": "f" * 64},
    ):
        save(path, dict(review, **update))
        with pytest.raises(ValueError):
            holdout.preflight(private, manifest)


def test_atomic_publication(tmp_path):
    path = tmp_path / "complete.json"

    def interrupt():
        raise InterruptedError()

    with pytest.raises(InterruptedError):
        holdout.publish(path, b"incomplete", interrupt)
    assert list(tmp_path.iterdir()) == []
    barrier = Barrier(2)

    def attempt(value):
        try:
            holdout.publish(path, value, lambda: barrier.wait(timeout=8))
            return value
        except FileExistsError:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(attempt, [b"first", b"second"]))
    assert outcomes.count(None) == 1
    assert path.read_bytes() in outcomes and list(tmp_path.iterdir()) == [path]


def test_demo_multiple_geographies_one_observation(tmp_path):
    start = datetime(2026, 11, 25, tzinfo=UTC)
    ticks = count()

    def clock():
        return start + timedelta(microseconds=next(ticks))

    repo = JobRepository(
        Database(StorageConfig(path=tmp_path / "demo.sqlite3", mode="demo")),
        now=lambda: start + timedelta(minutes=1),
    )
    repo.db.initialize()
    calls = []
    discovery = demo_discovery(clock, capture=calls)
    discovery.now = lambda: start
    report = asyncio.run(SyncCoordinator(repo).run(discovery, load_jobicy_config()))
    assert (
        report.outcome == "complete"
        and report.status["active"] == 5
        and report.status["closed"] == 1
    )
    assert report.writes["inserted"] == 6 and len(repo.list_jobs(fresh_active=True)) == 5
    assert next(ticks) >= 2
    assert len({url for url in calls if "geo=" in url}) >= 3


@pytest.mark.parametrize("mutation", ["unicode", "newline", "alternative"])
def test_offsets_survive_scoring_contracts(mutation):
    data = labels()
    row = data["requirements"][0]
    if mutation == "alternative":
        terms = row["groups"][0]["mentions"]
        row["groups"] = [dict(category="uncertain", mentions=[m]) for m in terms]
    else:
        row["text"] += "\r\nledger" if mutation == "newline" else " e\u0301"
    with pytest.raises(ValueError):
        validate_annotations(data, "holdout", VERSION)


def test_versioned_diagnostics_and_evidence():
    assert all(c["pass"] for c in diagnostics().values())
    before = {s.id: s for s in catalogs()[0].skills}
    revised = catalogs(VERSION)[0]
    after = {s.id: s for s in revised.skills}
    assert set(after) - set(before) == {"haskell", "opentelemetry"}
    assert all(s == after[k] for k, s in before.items())
    ext = RevisedExtractor(revised)
    assert [m.name for m in ext.extract("Golang OTel otel").mentions] == ["Go", "OpenTelemetry"]
    interpreter = RevisedInterpreter(ext)
    assert interpreter.interpret(job("0–7 years relevant experience.")).minimum_years is None
    assert (
        interpreter.experience("We require 3 years of Haskell experience.", ext).kind == "specific"
    )
    assert interpreter.experience("3 years of experience.", ext).kind == "general"
    phrase = "3 years of North Star Ledger experience."
    assert interpreter.experience(phrase, ext).kind == "specific"
    structured = job(phrase).model_copy(update={"years_required": 3})
    assert interpreter.interpret(structured).minimum_years is None
    contrast = evidence_contrast([0.4, 0.4, 0.15, 0.05])
    assert [(v["skills"], v["score"], v["available"]) for v in contrast.values()] == [
        (None, 0.8, 0.4),
        (0, 0.4, 0.8),
        (0, 0.4, 0.8),
        (1, 0.9, 0.8),
        (1, 0.9, 0.8),
    ]
