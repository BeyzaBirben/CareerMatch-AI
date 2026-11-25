from dataclasses import replace
from pathlib import Path

import pytest

from careermatch.matching.hybrid.evaluation import (
    evaluate,
    fingerprints,
    load_cases,
    measure_case,
    metrics,
    save,
    validate_report,
    variants,
)
from careermatch.matching.metrics import retrieval_metrics


def test_frozen_pools_and_rationales():
    import json

    from careermatch.matching.hybrid.evaluation import DEV

    old, dev = load_cases("shared"), load_cases("development")
    assert len(old) == 10 and len(dev) == 24 and len(fingerprints()) == 3
    assert all(len(c.jobs) == 10 and set(c.labels) == {j.external_id for j in c.jobs} for c in dev)
    assert all(c["rationale"].strip() for c in json.loads(DEV.read_text("utf-8"))["cases"])
    assert {c.language for c in dev} == {"en_en", "tr_tr", "en_tr", "tr_en"}
    with pytest.raises(ValueError):
        load_cases("production")


def test_metrics_and_ablations():
    ids = ["a", "b", "c", "d", "e"]
    labels = dict(zip(ids, [0, 2, 3, 1, 0], strict=True))
    result = metrics(ids, labels)
    for k in (3, 5):
        prior = retrieval_metrics(ids, labels, k=k)
        assert result[f"ndcg{k}"] == prior.ndcg_at_k and result[f"r{k}"] == prior.recall_at_k
    with pytest.raises(ValueError):
        metrics(ids[:2], labels)
    configs = variants()
    assert configs["D_skills"].weights.role == configs["D_skills"].weights.experience == 0
    assert configs["E_experience"].weights.role == 0 and configs["F_hybrid"].weights.role == 0.05
    assert all(sum(c.weights.model_dump().values()) == pytest.approx(1) for c in configs.values())


def test_fake_cannot_publish_quality_or_escape_output(ranker, tmp_path):
    with pytest.raises(ValueError, match="Real approved"):
        evaluate(ranker, "shared")
    with pytest.raises(ValueError):
        save({}, tmp_path / "report.json")


def test_labels_never_change_model_order(ranker):
    case = load_cases("development")[0]
    rows = ranker.rank(case.profile, ranker.build_index(case.jobs), preferences=case.preferences)
    modified = replace(case, labels=dict.fromkeys(case.labels, 0))
    before = measure_case(case, rows, variants())
    after = measure_case(modified, rows, variants())
    assert all(
        a["ranking"] == after["methods"][key]["ranking"] for key, a in before["methods"].items()
    )
    assert all(m["metrics"]["mrr"] == 0 for m in after["methods"].values())


def test_validator_rejects_wrong_configuration():
    with pytest.raises(ValueError, match="configurations"):
        validate_report({"cases": [], "configs": {}}, ())


def test_reports_are_exclusive(tmp_path, monkeypatch):
    import careermatch.matching.hybrid.evaluation as module

    monkeypatch.setattr(module, "OUTPUT", tmp_path)
    target = Path(tmp_path) / "result.json"
    save({"test": True}, target)
    with pytest.raises(FileExistsError):
        save({"test": False}, target)
    assert "true" in target.read_text("utf-8")
