import argparse
import hashlib
import json
import statistics
from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal, Protocol

from pydantic import Field

from careermatch.contracts.base import ContractModel
from careermatch.matching.corpus import TrainingCorpus
from careermatch.matching.exceptions import MatchingError, MatchingErrorCode
from careermatch.matching.metrics import RetrievalMetrics, retrieval_metrics
from careermatch.matching.models import TfidfConfig
from careermatch.matching.ranking import rank_jobs
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.schemas import CanonicalJob

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FIXTURES = PROJECT_ROOT / "tests/fixtures/tfidf"
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")]


class RetrievalResult(Protocol):
    @property
    def job(self) -> CanonicalJob: ...

    @property
    def job_identity(self) -> str: ...

    @property
    def cosine_similarity(self) -> float: ...

    @property
    def warnings(self) -> tuple[StrEnum, ...]: ...


class EvaluationJob(ContractModel):
    id: Identifier
    title: str = Field(min_length=1, max_length=500, repr=False)
    description: str = Field(default="", max_length=100_000, repr=False)


class RetrievalCase(ContractModel):
    id: Identifier
    language_pair: Literal["en_en", "tr_tr", "en_tr", "tr_en"]
    scenario: Literal[
        "strong_partial",
        "frontend",
        "data",
        "cross_language",
        "title_only",
        "unseen_terms",
        "zero_overlap",
        "multiple_relevant",
    ]
    candidate_text: str = Field(max_length=100_000, repr=False, exclude=True)
    jobs: tuple[EvaluationJob, ...] = Field(min_length=1, max_length=100)
    relevance: dict[Identifier, Annotated[int, Field(strict=True, ge=0, le=3)]]

    def canonical_jobs(self) -> tuple[CanonicalJob, ...]:
        return tuple(
            CanonicalJob(
                source="demo",
                external_id=job.id,
                title=job.title,
                description=job.description,
                description_quality="full" if job.description.strip() else "missing",
                source_state="demo",
                fetched_at=datetime(2026, 11, 24, tzinfo=UTC),
            )
            for job in self.jobs
        )


def _read_fixture(path: Path) -> dict:
    if path.stat().st_size > 512 * 1024:
        raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
    payload = json.loads(path.read_text("utf-8"))
    if not isinstance(payload, dict) or payload.get("synthetic_only") is not True:
        raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
    return payload


def load_evaluation_fixtures(
    directory: Path = DEFAULT_FIXTURES,
) -> tuple[TrainingCorpus, tuple[RetrievalCase, ...], str]:
    try:
        train_path, cases_path = directory / "training.json", directory / "evaluation.json"
        training, evaluation = _read_fixture(train_path), _read_fixture(cases_path)
        if training.get("split") != "train" or evaluation.get("split") != "test":
            raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
        corpus = TrainingCorpus(
            corpus_id="synthetic_tfidf_v1",
            source="synthetic",
            split="train",
            approved=True,
            documents=training["documents"],
        )
        cases = tuple(RetrievalCase.model_validate(case) for case in evaluation["cases"])
        if not cases or len(cases) > 100 or len({case.id for case in cases}) != len(cases):
            raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
        for case in cases:
            ids = {job.id for job in case.jobs}
            if len(ids) != len(case.jobs) or set(case.relevance) != ids:
                raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
        normalized_training = {" ".join(value.split()).casefold() for value in corpus.documents}
        evaluation_texts = [
            text
            for case in cases
            for text in (
                case.candidate_text,
                *(" ".join((job.title, job.description)).strip() for job in case.jobs),
            )
        ]
        if normalized_training & {" ".join(value.split()).casefold() for value in evaluation_texts}:
            raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
        fingerprint = hashlib.sha256(train_path.read_bytes() + cases_path.read_bytes()).hexdigest()
        return corpus, cases, fingerprint
    except MatchingError:
        raise
    except (OSError, ValueError, KeyError, TypeError):
        raise MatchingError(MatchingErrorCode.INVALID_EVALUATION) from None


def evaluate_cases(
    ranker: Callable[[str, tuple[CanonicalJob, ...]], tuple[RetrievalResult, ...]],
    cases: tuple[RetrievalCase, ...],
    *,
    k: int = 3,
) -> dict:
    results = []
    for case in cases:
        jobs = case.canonical_jobs()
        ranked = ranker(case.candidate_text, jobs)
        ranking = tuple(result.job_identity for result in ranked)
        if set(ranking) != {job.identity for job in jobs} or len(ranking) != len(jobs):
            raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
        labels = {job.identity: case.relevance[job.external_id] for job in jobs}
        metrics = retrieval_metrics(ranking, labels, k=k)
        results.append(
            {
                "case_id": case.id,
                "language_pair": case.language_pair,
                "scenario": case.scenario,
                "metrics": metrics.model_dump(),
                "ranking": [
                    {"job_id": result.job.external_id, "cosine": result.cosine_similarity}
                    for result in ranked
                ],
                "warning_codes": sorted(
                    {warning.value for result in ranked for warning in result.warnings}
                ),
            }
        )

    def average(rows: list[dict]) -> dict[str, float]:
        return {
            name: statistics.mean(row["metrics"][name] for row in rows) if rows else 0.0
            for name in RetrievalMetrics.model_fields
        }

    return {
        "k": k,
        "averaging": "macro_per_candidate",
        "evaluated_cases": len(results),
        "excluded_cases": 0,
        "invalid_cases": 0,
        "aggregate": average(results),
        "by_language_pair": {
            language: {
                "cases": sum(row["language_pair"] == language for row in results),
                "metrics": average([row for row in results if row["language_pair"] == language]),
            }
            for language in sorted({row["language_pair"] for row in results})
        },
        "cases": results,
        "precision_denominator": "k_even_when_fewer_results",
        "no_relevant_policy": "all_metrics_zero",
        "mrr_scope": "entire_returned_ranking",
        "unjudged_policy": "zero_relevance",
    }


def evaluate_suite(directory: Path = DEFAULT_FIXTURES, *, k: int = 3) -> dict:
    corpus, cases, fingerprint = load_evaluation_fixtures(directory)
    baseline = TfidfBaseline(TfidfConfig()).fit(corpus)
    result = evaluate_cases(
        lambda candidate, jobs: rank_jobs(baseline, candidate, jobs, top_k=len(jobs)),
        cases,
        k=k,
    )
    return {
        "synthetic_only": True,
        "suite_sha256": fingerprint,
        "config": baseline.config.model_dump(),
        "model": baseline.metadata.model_dump(),
        **result,
        "limitation": "same_author_synthetic_lexical_retrieval_not_real_world_hiring_quality",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline synthetic TF-IDF retrieval evaluation.")
    parser.add_argument(
        "--output", type=Path, default=PROJECT_ROOT / "data/processed/tfidf_evaluation/report.json"
    )
    parser.add_argument("--k", type=int, default=3)
    arguments = parser.parse_args(argv)
    try:
        output = arguments.output.resolve()
        if not output.is_relative_to((PROJECT_ROOT / "data/processed/tfidf_evaluation").resolve()):
            raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
        result = evaluate_suite(k=arguments.k)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (MatchingError, OSError):
        parser.exit(2, "TF-IDF evaluation failed or output already exists.\n")
    print(
        json.dumps(
            {key: result[key] for key in ("evaluated_cases", "aggregate", "model")}, sort_keys=True
        )
    )
    return 0
