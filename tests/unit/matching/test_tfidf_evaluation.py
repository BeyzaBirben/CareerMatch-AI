import json
import shutil

import pytest

from careermatch.matching import MatchingError, rank_jobs
from careermatch.matching.evaluation import (
    DEFAULT_FIXTURES,
    evaluate_cases,
    evaluate_suite,
    load_evaluation_fixtures,
    main,
)


def test_evaluation_is_reproducible_and_reports_case_counts():
    left, right = evaluate_suite(), evaluate_suite()
    assert left == right
    assert left["evaluated_cases"] == 10
    assert left["excluded_cases"] == left["invalid_cases"] == 0
    assert left["model"]["corpus"]["split"] == "train"
    assert left["model"]["corpus"]["document_count"] == 24
    assert all(0 <= score <= 1 for score in left["aggregate"].values())
    assert {"en_en", "tr_tr", "en_tr", "tr_en"} == set(left["by_language_pair"])


def test_lexical_cross_language_and_unseen_limitations_are_measured():
    report = evaluate_suite()
    cases = {case["case_id"]: case for case in report["cases"]}
    for identifier in ("english_backend", "turkish_data"):
        assert cases[identifier]["ranking"][0]["job_id"] == "strong"
        assert cases[identifier]["metrics"]["mrr"] == 1.0
    assert cases["turkish_backend"]["ranking"][0]["job_id"] == "unrelated"
    assert cases["turkish_backend"]["metrics"]["mrr"] == 0.5
    cross = cases["cross_language_no_shared"]
    assert cross["ranking"][0]["job_id"] == "a_distractor"
    assert cross["metrics"]["mrr"] < 1.0
    unseen = cases["unseen_terms"]
    assert all(result["cosine"] == 0 for result in unseen["ranking"])
    assert "CANDIDATE_ZERO_VECTOR" in unseen["warning_codes"]


def test_shared_evaluation_harness_can_reuse_a_fitted_model(baseline):
    _, cases, _ = load_evaluation_fixtures()
    report = evaluate_cases(
        lambda candidate, jobs: rank_jobs(baseline, candidate, jobs, top_k=len(jobs)),
        cases,
    )
    assert report["aggregate"] == evaluate_suite()["aggregate"]


@pytest.mark.parametrize(
    "mutation",
    [
        "wrong_split",
        "not_synthetic",
        "duplicate_case",
        "unknown_judgment",
        "training_leak",
        "invalid_json",
    ],
)
def test_invalid_evaluation_fixtures_are_rejected(mutation, tmp_path):
    directory = tmp_path / "fixtures"
    shutil.copytree(DEFAULT_FIXTURES, directory)
    path = directory / "evaluation.json"
    data = json.loads(path.read_text("utf-8"))
    if mutation == "wrong_split":
        data["split"] = "train"
    elif mutation == "not_synthetic":
        data["synthetic_only"] = False
    elif mutation == "duplicate_case":
        data["cases"].append(data["cases"][0])
    elif mutation == "unknown_judgment":
        data["cases"][0]["relevance"]["unknown"] = 1
    elif mutation == "training_leak":
        train = json.loads((directory / "training.json").read_text("utf-8"))
        data["cases"][0]["candidate_text"] = train["documents"][0]
    path.write_text("{" if mutation == "invalid_json" else json.dumps(data), encoding="utf-8")
    with pytest.raises(MatchingError):
        load_evaluation_fixtures(directory)


def test_evaluation_cli_writes_safe_json_and_refuses_overwrite(tmp_path, monkeypatch, capsys):
    import careermatch.matching.evaluation as evaluation

    monkeypatch.setattr(evaluation, "PROJECT_ROOT", tmp_path)
    output = tmp_path / "data/processed/tfidf_evaluation/report.json"
    assert main(["--output", str(output)]) == 0
    report = json.loads(output.read_text("utf-8"))
    assert report["evaluated_cases"] == 10
    text = output.read_text("utf-8") + capsys.readouterr().out
    assert "candidate_text" not in text and '"description"' not in text
    assert "Experienced in Python" not in text
    with pytest.raises(SystemExit) as error:
        main(["--output", str(output)])
    assert error.value.code == 2


def test_cli_refuses_output_outside_report_directory(tmp_path):
    with pytest.raises(SystemExit) as error:
        main(["--output", str(tmp_path / "unsafe.json")])
    assert error.value.code == 2
