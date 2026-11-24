import copy
import json
import statistics

import pytest

from careermatch.matching.embeddings import EmbeddingConfig, EmbeddingError, evaluation
from careermatch.matching.embeddings.config import MODEL_REVISION
from careermatch.matching.evaluation import evaluate_cases, evaluate_suite, load_evaluation_fixtures
from careermatch.matching.metrics import retrieval_metrics


@pytest.fixture
def mocked_reports():
    lexical = evaluate_suite()
    semantic = copy.deepcopy(lexical)
    semantic["test_only_mocked_report"] = True
    semantic["real_model_verified"] = True
    semantic["config"] = EmbeddingConfig().model_dump(mode="json")
    semantic["model"] = {
        "method": "multilingual_e5_small_v1",
        "model_revision": MODEL_REVISION,
        "model_name": "intfloat/multilingual-e5-small",
        "model_id": "0" * 64,
    }
    return lexical, semantic


def test_mocked_comparison_structures_validate_and_difference_is_calculated(mocked_reports):
    lexical, semantic = mocked_reports
    report = evaluation.compare_reports(lexical, semantic)
    assert report["evaluated_cases"] == 10
    assert all(metric["difference"] == 0 for metric in report["metrics"].values())
    assert report["benchmark_role"] == "shared_development_not_independent_final_test"


def test_mocked_changed_ranking_produces_real_metric_differences(mocked_reports):
    lexical, semantic = mocked_reports
    row = next(row for row in semantic["cases"] if row["case_id"] == "turkish_backend")
    row["ranking"] = [
        {"job_id": identifier, "cosine": score}
        for identifier, score in (("strong", 0.9), ("partial", 0.8), ("unrelated", 0.7))
    ]
    _, cases, _ = load_evaluation_fixtures()
    case = next(case for case in cases if case.id == row["case_id"])
    row["metrics"] = retrieval_metrics(
        ["strong", "partial", "unrelated"], case.relevance, k=3
    ).model_dump()
    for key in semantic["aggregate"]:
        semantic["aggregate"][key] = statistics.mean(
            item["metrics"][key] for item in semantic["cases"]
        )
        group = [item for item in semantic["cases"] if item["language_pair"] == "tr_tr"]
        semantic["by_language_pair"]["tr_tr"]["metrics"][key] = statistics.mean(
            item["metrics"][key] for item in group
        )
    result = evaluation.compare_reports(lexical, semantic)
    assert result["metrics"]["mrr"]["difference"] == pytest.approx(0.05)
    assert result["metrics"]["ndcg_at_k"]["difference"] > 0
    assert (
        next(item for item in result["error_analysis"] if item["case_id"] == "turkish_backend")[
            "outcome"
        ]
        == "semantic_higher"
    )


@pytest.mark.parametrize(
    "change",
    [
        "fingerprint",
        "k",
        "averaging",
        "mrr",
        "model",
        "fake",
        "revision",
        "cases",
        "ranking",
        "metrics",
        "aggregate",
        "language",
    ],
)
def test_incompatible_or_tampered_reports_rejected(change, mocked_reports):
    lexical, semantic = mocked_reports
    if change == "fingerprint":
        semantic["suite_sha256"] = "0" * 64
    elif change == "k":
        semantic["k"] = 2
    elif change == "averaging":
        semantic["averaging"] = "micro"
    elif change == "mrr":
        semantic["mrr_scope"] = "top_k"
    elif change == "model":
        semantic["model"]["method"] = "random"
    elif change == "fake":
        semantic["real_model_verified"] = False
    elif change == "revision":
        semantic["model"]["model_revision"] = "b" * 40
    elif change == "cases":
        semantic["cases"].pop()
    elif change == "ranking":
        semantic["cases"][0]["ranking"][0]["job_id"] = "unknown"
    elif change == "metrics":
        semantic["cases"][0]["metrics"]["mrr"] = 0.123
    elif change == "aggregate":
        semantic["aggregate"]["mrr"] = 0.123
    else:
        semantic["by_language_pair"]["en_en"]["cases"] = 100
    with pytest.raises(EmbeddingError):
        evaluation.compare_reports(lexical, semantic)


def test_fake_backend_cannot_generate_a_real_model_quality_report(encoder):
    with pytest.raises(EmbeddingError):
        evaluation.evaluate_semantic_model(encoder)


def test_evaluation_uses_the_unchanged_task07_fingerprint():
    _, cases, fingerprint = load_evaluation_fixtures()
    report = evaluate_suite()
    assert report["suite_sha256"] == fingerprint
    assert len(cases) == 10
    assert report["aggregate"]["mrr"] == pytest.approx(0.7333333333333333)


def test_shared_metric_harness_accepts_semantic_result_protocol(encoder):
    from careermatch.matching.embeddings import rank_semantic_jobs

    _, cases, _ = load_evaluation_fixtures()
    result = evaluate_cases(
        lambda candidate, jobs: rank_semantic_jobs(encoder, candidate, jobs, top_k=len(jobs)),
        cases,
    )
    assert result["evaluated_cases"] == 10
    assert result["mrr_scope"] == "entire_returned_ranking"
    assert result["precision_denominator"] == "k_even_when_fewer_results"


def test_safe_report_output_cannot_escape_or_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "REPORT_ROOT", tmp_path / "reports")
    path = evaluation.REPORT_ROOT / "safe.json"
    evaluation.write_report({"test_only": True}, path)
    assert json.loads(path.read_text("utf-8")) == {"test_only": True}
    with pytest.raises(EmbeddingError):
        evaluation.write_report({}, path)
    with pytest.raises(EmbeddingError):
        evaluation.write_report({}, tmp_path / "unsafe.json")


def test_comparison_cli_with_explicitly_mocked_input_reports(
    tmp_path, monkeypatch, mocked_reports, capsys
):
    monkeypatch.setattr(evaluation, "REPORT_ROOT", tmp_path / "reports")
    paths = [tmp_path / "lexical.json", tmp_path / "mocked_semantic.json"]
    for path, report in zip(paths, mocked_reports, strict=True):
        path.write_text(json.dumps(report), encoding="utf-8")
    output = evaluation.REPORT_ROOT / "comparison.json"
    assert (
        evaluation.comparison_main(
            [
                "--tfidf",
                str(paths[0]),
                "--semantic",
                str(paths[1]),
                "--output",
                str(output),
            ]
        )
        == 0
    )
    assert output.exists()
    assert "candidate_text" not in output.read_text("utf-8") + capsys.readouterr().out


@pytest.mark.parametrize("change", ["semantic_config", "tfidf_config", "training_fingerprint"])
def test_configuration_and_training_provenance_are_checked(change, mocked_reports):
    lexical, semantic = mocked_reports
    if change == "semantic_config":
        semantic["config"]["model_revision"] = "b" * 40
    elif change == "tfidf_config":
        lexical["config"]["max_df"] = 1
    else:
        lexical["model"]["corpus"]["fingerprint"] = "0" * 64
    with pytest.raises(EmbeddingError):
        evaluation.compare_reports(lexical, semantic)
