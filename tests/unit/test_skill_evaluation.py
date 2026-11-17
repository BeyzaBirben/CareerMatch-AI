import pytest

from careermatch.skills import SkillExtractor
from careermatch.skills.evaluation import EvaluationCase, evaluate_cases

pytestmark = pytest.mark.usefixtures("offline_network")


def test_micro_metrics_report_actual_false_positives_and_negatives() -> None:
    cases = (
        EvaluationCase(id="positive", split="development", text="Python", expected=("python",)),
        EvaluationCase(id="false_positive", split="development", text="Docker", expected=()),
        EvaluationCase(id="false_negative", split="development", text="Unknown", expected=("sql",)),
    )
    result = evaluate_cases(SkillExtractor(), cases)
    assert result["true_positives"] == 1
    assert result["false_positives"] == 1
    assert result["false_negatives"] == 1
    assert result["precision"] == result["recall"] == result["f1"] == 0.5
    assert {case["case_id"] for case in result["failures"]} == {"false_positive", "false_negative"}
    assert "text" not in str(result)


def test_empty_evaluation_uses_documented_zero_denominators() -> None:
    result = evaluate_cases(SkillExtractor(), ())
    assert result["precision"] == result["recall"] == result["f1"] == 0.0
    assert result["cases"] == 0
