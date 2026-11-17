import argparse
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import Text
from careermatch.skills.exceptions import SkillErrorCode, SkillExtractionError
from careermatch.skills.extractor import SkillExtractor

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SUITE = PROJECT_ROOT / "tests/fixtures/skills/evaluation.json"


class EvaluationCase(ContractModel):
    id: Text = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    split: Literal["development", "held_out"]
    text: str = Field(repr=False, max_length=200_000)
    expected: tuple[str, ...]


def evaluate_cases(extractor: SkillExtractor, cases: tuple[EvaluationCase, ...]) -> dict:
    known_ids = {skill.id for skill in extractor.taxonomy.skills}
    true_positives = false_positives = false_negatives = exact = 0
    failures = []
    for case in cases:
        expected = set(case.expected)
        if not expected <= known_ids:
            raise SkillExtractionError(SkillErrorCode.INVALID_TAXONOMY)
        predicted = set(extractor.extract(case.text).detected_skill_ids)
        tp, fp, fn = predicted & expected, predicted - expected, expected - predicted
        true_positives += len(tp)
        false_positives += len(fp)
        false_negatives += len(fn)
        exact += not fp and not fn
        if fp or fn:
            failures.append(
                {
                    "case_id": case.id,
                    "false_positive_skill_ids": sorted(fp),
                    "false_negative_skill_ids": sorted(fn),
                }
            )
    precision = (
        true_positives / (true_positives + false_positives)
        if true_positives + false_positives
        else 0.0
    )
    recall = (
        true_positives / (true_positives + false_negatives)
        if true_positives + false_negatives
        else 0.0
    )
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "cases": len(cases),
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "exact_match_cases": exact,
        "failures": failures,
        "zero_denominator_policy": "zero",
    }


def evaluate_suite(path: Path = DEFAULT_SUITE) -> dict:
    try:
        if path.stat().st_size > 256 * 1024:
            raise SkillExtractionError(SkillErrorCode.RESOURCE_LIMIT_EXCEEDED)
        payload = json.loads(path.read_text("utf-8"))
        if not isinstance(payload, dict) or payload.get("synthetic_only") is not True:
            raise SkillExtractionError(SkillErrorCode.INVALID_TEXT)
        cases = tuple(EvaluationCase.model_validate(case) for case in payload["cases"])
        if len(cases) > 500 or len({case.id for case in cases}) != len(cases):
            raise SkillExtractionError(SkillErrorCode.INVALID_TEXT)
        extractor = SkillExtractor()
        splits = {
            split: evaluate_cases(extractor, tuple(case for case in cases if case.split == split))
            for split in ("development", "held_out")
        }
        return {
            "synthetic_only": True,
            "taxonomy_version": extractor.taxonomy.version,
            "suite_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "label_comparison": "per_case_exact_canonical_skill_id_sets",
            "averaging": "micro",
            "splits": splits,
            "limitation": "synthetic_same_author_cases_not_blind_or_real_world_evidence",
        }
    except SkillExtractionError:
        raise
    except (OSError, ValueError, KeyError, TypeError, ValidationError):
        raise SkillExtractionError(SkillErrorCode.INVALID_TEXT) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate only the labeled synthetic skill suite.")
    parser.add_argument(
        "--output", type=Path, default=PROJECT_ROOT / "data/processed/skill_evaluation/report.json"
    )
    arguments = parser.parse_args(argv)
    try:
        output = arguments.output.resolve()
        if not output.is_relative_to((PROJECT_ROOT / "data/processed").resolve()):
            raise SkillExtractionError(SkillErrorCode.INVALID_TEXT)
        result = evaluate_suite()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (SkillExtractionError, OSError) as error:
        message = (
            str(error) if isinstance(error, SkillExtractionError) else "Output could not be saved."
        )
        parser.exit(2, message + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0
