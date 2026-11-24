import argparse
import json
import math
import statistics
from pathlib import Path

from careermatch.matching.corpus import prepare_corpus
from careermatch.matching.embeddings.config import (
    MODEL_NAME,
    MODEL_REVISION,
    PROJECT_ROOT,
    EmbeddingConfig,
)
from careermatch.matching.embeddings.encoder import SemanticEncoder
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.matching.embeddings.ranking import rank_semantic_jobs
from careermatch.matching.evaluation import evaluate_cases, load_evaluation_fixtures
from careermatch.matching.metrics import RetrievalMetrics, retrieval_metrics
from careermatch.matching.models import MatchingLimits, ModelMetadata, TfidfConfig
from careermatch.matching.tfidf_baseline import canonical_json

REPORT_ROOT = PROJECT_ROOT / "data/processed/embedding_evaluation"
METRIC_POLICY = {
    "averaging": "macro_per_candidate",
    "precision_denominator": "k_even_when_fewer_results",
    "no_relevant_policy": "all_metrics_zero",
    "mrr_scope": "entire_returned_ranking",
    "unjudged_policy": "zero_relevance",
}


def evaluate_semantic_model(encoder: SemanticEncoder, *, k: int = 3) -> dict:
    if not encoder.real_model:
        raise EmbeddingError(EmbeddingErrorCode.MODEL_UNAVAILABLE)
    _, cases, fingerprint = load_evaluation_fixtures()
    result = evaluate_cases(
        lambda candidate, jobs: rank_semantic_jobs(encoder, candidate, jobs, top_k=len(jobs)),
        cases,
        k=k,
    )
    return {
        "synthetic_only": True,
        "real_model_verified": True,
        "suite_sha256": fingerprint,
        "config": encoder.config.model_dump(mode="json"),
        "model": {
            "method": "multilingual_e5_small_v1",
            "model_name": MODEL_NAME,
            "model_id": encoder.model_id,
            "model_revision": encoder.config.model_revision,
            "dependencies": encoder.runtime_versions,
            "training": "frozen_pretrained_zero_shot",
        },
        "cache": encoder.cache.statistics(),
        **result,
        "limitation": "shared_development_benchmark_not_unseen_final_or_real_hiring_quality",
    }


def _validate_report(report: dict, *, semantic: bool) -> dict[str, dict]:
    corpus, cases, fingerprint = load_evaluation_fixtures()
    expected_method = "multilingual_e5_small_v1" if semantic else "tfidf_word_v1"
    try:
        if (
            report["suite_sha256"] != fingerprint
            or report["k"] != 3
            or report["model"]["method"] != expected_method
            or report["synthetic_only"] is not True
            or report["evaluated_cases"] != len(cases)
            or report["excluded_cases"] != 0
            or report["invalid_cases"] != 0
            or any(report[key] != value for key, value in METRIC_POLICY.items())
        ):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        if semantic and (
            report["real_model_verified"] is not True
            or report["model"]["model_revision"] != MODEL_REVISION
        ):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        if semantic:
            config = EmbeddingConfig.model_validate(report["config"])
            if (
                config.model_revision != report["model"]["model_revision"]
                or config.model_name != report["model"]["model_name"]
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        else:
            config = TfidfConfig.model_validate(report["config"])
            metadata = ModelMetadata.model_validate(report["model"])
            _, expected_corpus = prepare_corpus(corpus, MatchingLimits(), casing=config.casing)
            if metadata.corpus != expected_corpus or canonical_json(
                config.model_dump()
            ) != canonical_json(TfidfConfig().model_dump()):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        expected_languages = {case.language_pair for case in cases}
        if set(report["by_language_pair"]) != expected_languages:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        rows = {row["case_id"]: row for row in report["cases"]}
        if len(rows) != len(report["cases"]) or set(rows) != {case.id for case in cases}:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        for case in cases:
            row = rows[case.id]
            ids = tuple(item["job_id"] for item in row["ranking"])
            if (
                len(ids) != len(case.jobs)
                or set(ids) != set(case.relevance)
                or row["language_pair"] != case.language_pair
                or row["scenario"] != case.scenario
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
            scores = [item["cosine"] for item in row["ranking"]]
            lower = -1.0 if semantic else 0.0
            if any(
                type(score) not in (int, float)
                or not math.isfinite(score)
                or not lower <= score <= 1
                for score in scores
            ) or scores != sorted(scores, reverse=True):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
            if any(
                scores[position] == scores[position + 1] and ids[position] > ids[position + 1]
                for position in range(len(ids) - 1)
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
            metrics = retrieval_metrics(ids, case.relevance, k=3).model_dump()
            if any(
                not math.isclose(row["metrics"][key], value, abs_tol=1e-12)
                for key, value in metrics.items()
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        for key in RetrievalMetrics.model_fields:
            average = statistics.mean(row["metrics"][key] for row in rows.values())
            if not math.isclose(report["aggregate"][key], average, abs_tol=1e-12):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        for language in {case.language_pair for case in cases}:
            group = [row for row in rows.values() if row["language_pair"] == language]
            recorded = report["by_language_pair"][language]
            if recorded["cases"] != len(group) or any(
                not math.isclose(
                    recorded["metrics"][key],
                    statistics.mean(row["metrics"][key] for row in group),
                    abs_tol=1e-12,
                )
                for key in RetrievalMetrics.model_fields
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
        return rows
    except EmbeddingError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT) from None


def compare_reports(tfidf: dict, semantic: dict) -> dict:
    lexical_rows = _validate_report(tfidf, semantic=False)
    semantic_rows = _validate_report(semantic, semantic=True)
    _, cases, fingerprint = load_evaluation_fixtures()
    differences = {
        key: {
            "tfidf": tfidf["aggregate"][key],
            "semantic": semantic["aggregate"][key],
            "difference": semantic["aggregate"][key] - tfidf["aggregate"][key],
        }
        for key in RetrievalMetrics.model_fields
    }
    analysis = []
    for case in cases:
        lexical, dense = lexical_rows[case.id], semantic_rows[case.id]
        lexical_ids = [row["job_id"] for row in lexical["ranking"]]
        dense_ids = [row["job_id"] for row in dense["ranking"]]
        delta = dense["metrics"]["ndcg_at_k"] - lexical["metrics"]["ndcg_at_k"]
        relevant = {identifier for identifier, grade in case.relevance.items() if grade > 0}
        analysis.append(
            {
                "case_id": case.id,
                "language_pair": case.language_pair,
                "tfidf_ranking": lexical_ids,
                "semantic_ranking": dense_ids,
                "tfidf_metrics": lexical["metrics"],
                "semantic_metrics": dense["metrics"],
                "ndcg_difference": delta,
                "outcome": "semantic_higher"
                if delta > 1e-12
                else ("tfidf_higher" if delta < -1e-12 else "equal"),
                "both_top1_relevant": bool(
                    relevant and lexical_ids[0] in relevant and dense_ids[0] in relevant
                ),
                "both_top1_irrelevant": bool(
                    relevant and lexical_ids[0] not in relevant and dense_ids[0] not in relevant
                ),
                "no_relevant_jobs": not relevant,
            }
        )
    return {
        "synthetic_only": True,
        "real_model_verified": True,
        "suite_sha256": fingerprint,
        "benchmark_role": "shared_development_not_independent_final_test",
        "k": 3,
        "evaluated_cases": len(cases),
        "metrics": differences,
        "tfidf_model": tfidf["model"],
        "semantic_model": semantic["model"],
        "by_language_pair": {
            language: {
                "cases": tfidf["by_language_pair"][language]["cases"],
                "tfidf": tfidf["by_language_pair"][language]["metrics"],
                "semantic": semantic["by_language_pair"][language]["metrics"],
                "difference": {
                    key: semantic["by_language_pair"][language]["metrics"][key]
                    - tfidf["by_language_pair"][language]["metrics"][key]
                    for key in RetrievalMetrics.model_fields
                },
            }
            for language in sorted(tfidf["by_language_pair"])
        },
        "error_analysis": analysis,
    }


def write_report(report: dict, output: Path) -> None:
    output = output.resolve()
    if not output.is_relative_to(REPORT_ROOT.resolve()) or output.suffix != ".json":
        raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")
    except FileExistsError:
        raise EmbeddingError(EmbeddingErrorCode.OUTPUT_EXISTS) from None
    except (OSError, ValueError, TypeError):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT) from None


def semantic_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate real local E5 on unchanged synthetic fixtures."
    )
    parser.add_argument("--output", type=Path, default=REPORT_ROOT / "semantic.json")
    arguments = parser.parse_args(argv)
    try:
        report = evaluate_semantic_model(SemanticEncoder())
        write_report(report, arguments.output)
    except EmbeddingError as error:
        parser.exit(2, str(error) + "\n")
    print(
        json.dumps(
            {key: report[key] for key in ("aggregate", "model", "evaluated_cases")}, sort_keys=True
        )
    )
    return 0


def comparison_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare compatible measured lexical and semantic reports."
    )
    parser.add_argument("--tfidf", type=Path, required=True)
    parser.add_argument("--semantic", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=REPORT_ROOT / "comparison.json")
    arguments = parser.parse_args(argv)
    try:
        reports = []
        for path in (arguments.tfidf, arguments.semantic):
            if path.stat().st_size > 1024 * 1024:
                raise EmbeddingError(EmbeddingErrorCode.INVALID_REPORT)
            reports.append(json.loads(path.read_text("utf-8")))
        report = compare_reports(*reports)
        write_report(report, arguments.output)
    except (EmbeddingError, OSError, ValueError, TypeError):
        parser.exit(2, "Matching reports are incompatible or unavailable.\n")
    print(json.dumps(report["metrics"], sort_keys=True))
    return 0
