from copy import deepcopy
from types import SimpleNamespace

import pytest

from scripts import evaluate_exploratory as cli
from scripts.exploratory import inputs, measures, profiles, report, result


@pytest.fixture
def study(tmp_path, monkeypatch):
    methods = measures.METHODS
    jobs = [
        dict(id="toy_" + lang, text="Task " + lang, title="Developer", language=lang)
        for lang in ("en", "tr")
    ]
    cases = [
        dict(
            id="case_" + lang,
            family="family_" + lang,
            language=lang,
            role="Backend Developer",
            years=None,
            text="PRIVATE TEXT " + lang,
            grades={"toy_en": 2, "toy_tr": 1},
        )
        for lang in ("en", "tr")
    ]
    primary = dict(candidates=cases, jobs=jobs)
    sensitivity = deepcopy(primary)
    sensitivity["candidates"][0]["grades"]["toy_tr"] = 3
    annotations = dict(
        requirements=[
            dict(
                id="p",
                text="SQL or Python preferred.",
                groups=[
                    dict(category="preferred", mentions=[dict(skill="SQL"), dict(skill="Python")])
                ],
            )
        ],
        roles=[
            dict(id="r1", text="Unknown title", primary=None),
            dict(id="r2", text="Backend Developer", primary="backend_developer"),
        ],
        experience=[
            dict(id="e1", text="3-5 years", kind="general", minimum=3, maximum=5),
            dict(id="e2", text="5 years", kind="preferred", minimum=5, maximum=None),
            dict(id="e3", text="Unspecified", kind="unknown", minimum=None, maximum=None),
        ],
    )
    data = dict(primary=primary, sensitivity=sensitivity)
    review = dict(
        methodology="synthetic self-test",
        independent=False,
        agreement="unmeasured",
        second_review="test only",
        ai_reviewed={},
        human_completed_total=0,
        human_population=0,
        overlap_audit="test overlap",
        ambiguities=[],
    )
    b = dict(
        data=data,
        labels=annotations,
        review=review,
        plan=dict(
            legacy_weights=[0.5, 0.35, 0.1, 0.05],
            experimental_weights=[0.4, 0.4, 0.15, 0.05],
            uncertainty=dict(seed=15026, resamples=2000),
            extraction=dict(role_sets=[dict(exclude=[]), dict(exclude=["r1"])]),
        ),
        manifest=dict(sha256={}, models={}),
        runtime={},
        python="synthetic",
        ceilings={v: measures.label_statistics(d) for v, d in data.items()},
    )
    extra = dict(
        components=dict(retrieval=1.0, skills=0.0, role=0.0, experience=0.0),
        evaluated=["required_skills"],
        weight=1.0,
        basis="retrieval_and_structured",
    )
    ranks = {
        m: {
            c["id"]: [
                dict(id=j["id"], score=(0.5 if m == "legacy" else 0.4), **deepcopy(extra))
                if m in measures.HYBRIDS
                else dict(id=j["id"], score=1.0)
                for j in jobs
            ]
            for c in cases
        }
        for m in methods
    }
    ext = dict(
        requirements={"p": [dict(category="required", skills=["Python", "SQL"])]},
        roles=dict(r1=None, r2="backend_developer"),
        experience={
            "e1": dict(kind="general", minimum=4, maximum=5),
            "e2": dict(kind="unknown", minimum=None, maximum=None),
            "e3": dict(kind="unknown", minimum=None, maximum=None),
        },
    )
    snap = dict(rankings=ranks, extraction={m: deepcopy(ext) for m in measures.HYBRIDS})
    calls = []

    def predictor(source, models):
        assert "grades" not in source["candidates"][0]
        assert set(source["annotations"]["requirements"][0]) == {"id", "text"}
        calls.append(1)
        return snap

    monkeypatch.setattr(result, "OUTPUT", tmp_path)
    monkeypatch.setattr(report, "OUTPUT", tmp_path)
    monkeypatch.setattr(result, "generate", predictor)
    monkeypatch.setattr(result, "validate", lambda: b)
    monkeypatch.setattr(inputs, "validate", lambda: b)
    monkeypatch.setattr(profiles, "resources", lambda: None)
    return b, snap, calls, tmp_path


def test_cli_and_metric_reproduction(study, monkeypatch, capsys):
    b, snap, calls, path = study
    assert cli.main(["validate"]) == 0
    assert cli.main(["verify"]) == cli.main(["report"]) == 1
    assert cli.main(["run"]) == 0 and calls == [1]
    before = (path / "result.json").read_bytes()
    assert cli.main(["run"]) == 1 and before == (path / "result.json").read_bytes()
    assert cli.main(["verify"]) == 0
    doc = result.verify()
    stats = doc["extraction"]["legacy"]
    assert stats["groups"]["fp"] == stats["groups"]["fn"] == 1
    assert stats["false_mandatory"] == dict(count=1, rate=1.0, denominator=1, non_required_gold=1)
    assert stats["roles"]["all"]["abstention"] == 1
    assert stats["roles"]["without_overlap"]["abstention"] is None
    assert stats["experience"]["numeric_n"] == 1 and stats["experience"]["numeric_mae"] == 1
    assert stats["experience"]["minimum_exact"] == 1 / 3 and stats["experience"]["range_exact"] == 0
    assert doc["metrics"]["primary"]["en_tr"]["legacy"]["macro"]["mrr"] == 0
    assert doc["metrics"]["sensitivity"]["en_tr"]["legacy"]["macro"]["mrr"] == 1
    assert doc["evidence"]["legacy"]["macro"]["skills"] == 1
    gold = deepcopy(snap["extraction"]["legacy"])
    gold["requirements"]["p"][0].update(category="preferred", skills=["SQL", "Python"])
    assert measures.extraction(b["labels"], gold, ["r1"])["groups"]["tp"] == 1
    exporter = report.export
    monkeypatch.setattr(report, "export", lambda doc, target: exporter(doc, target, synthetic=True))
    assert cli.main(["report"]) == 0 and calls == [1]
    exporter(result.verify(), path / "repeat", synthetic=True)
    assert all(
        p.read_bytes() == (path / "repeat" / p.name).read_bytes()
        for p in (path / "report").iterdir()
    )
    assert len(list((path / "report").glob("*.svg"))) == 12
    for p in (path / "report").glob("*.csv"):
        assert "Synthetic self-test" in p.read_text() and p.with_suffix(".png").exists()
    assert "PRIVATE TEXT" not in str(capsys.readouterr()) and b"PRIVATE TEXT" not in before
    bad = inputs.parse_json(before)["result"]
    bad["schema_version"] = "holdout"
    (path / "result.json").write_bytes(
        inputs.encoded(dict(result=bad, sha256=inputs.sha(inputs.encoded(bad))))
    )
    assert cli.main(["verify"]) == cli.main(["report"]) == 1


@pytest.mark.parametrize(
    "defect", ["duplicate", "missing", "unknown", "nan", "weight", "order", "profile", "candidate"]
)
def test_invalid_predictions(study, defect):
    b, snap, _, _ = study
    rows = snap["rankings"]["legacy"]["case_en"]
    if defect == "duplicate":
        rows.append(rows[0])
    elif defect == "missing":
        rows.pop()
    elif defect == "unknown":
        rows[0]["id"] = "unexpected"
    elif defect == "nan":
        rows[0]["score"] = float("nan")
    elif defect == "weight":
        rows[0]["weight"] = 0.5
    elif defect == "order":
        rows.reverse()
    elif defect == "profile":
        del snap["extraction"]["experimental-1.1.0"]
    else:
        del snap["rankings"]["TF-IDF"]["case_en"]
    with pytest.raises(ValueError):
        result.validate_snapshot(snap, b)


def test_change_before_publication(study, monkeypatch):
    b, _, _, path = study
    changed = deepcopy(b)
    changed["manifest"]["sha256"] = {"ranking": "changed"}
    sequence = iter([b, changed])
    monkeypatch.setattr(result, "validate", lambda: next(sequence))
    assert cli.main(["run"]) == 1 and not list(path.iterdir())


def test_worker_identity_and_self_test_dispatch(monkeypatch, tmp_path):
    monkeypatch.setattr(
        profiles.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=0, stdout=b'{"profile":"experimental-1.2.0"}'),
    )
    with pytest.raises(ValueError, match="incorrect profile"):
        profiles.worker(tmp_path, {}, dict(profile="experimental-1.1.0"))
    seen = []

    def invoke(args, **kwargs):
        seen.append(args)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(cli.subprocess, "run", invoke)
    assert cli.main(["self-test"]) == 0 and "pytest" in seen[0]
