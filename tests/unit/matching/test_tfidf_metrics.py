import math

import pytest

from careermatch.matching import MatchingError, retrieval_metrics


def test_binary_metrics_have_known_exact_values():
    result = retrieval_metrics(["a", "b", "c", "d"], {"a": 0, "b": 1, "c": 1, "d": 0}, k=3)
    assert result.precision_at_k == pytest.approx(2 / 3)
    assert result.recall_at_k == 1.0
    assert result.mrr == 0.5
    assert result.ndcg_at_k == pytest.approx(
        (1 / math.log2(3) + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    )


def test_graded_ndcg_uses_exponential_gain():
    result = retrieval_metrics(["a", "b"], {"a": 1, "b": 3}, k=2)
    expected = (1 + 7 / math.log2(3)) / (7 + 1 / math.log2(3))
    assert result.ndcg_at_k == pytest.approx(expected)
    assert result.precision_at_k == result.recall_at_k == result.mrr == 1


@pytest.mark.parametrize(
    "ranking,relevance",
    [
        ([], {}),
        (["a"], {"a": 0}),
        (["a", "b"], {"a": 0, "b": 0}),
    ],
)
def test_no_relevant_documents_returns_all_zero(ranking, relevance):
    result = retrieval_metrics(ranking, relevance, k=3)
    assert all(score == 0 for score in result.model_dump().values())


def test_precision_denominator_is_k_even_with_fewer_results():
    result = retrieval_metrics(["a"], {"a": 1, "b": 1}, k=3)
    assert result.precision_at_k == pytest.approx(1 / 3)
    assert result.recall_at_k == 0.5


def test_mrr_is_full_ranking_and_unjudged_results_are_zero():
    result = retrieval_metrics(["unknown", "a", "b"], {"b": 1}, k=1)
    assert result.precision_at_k == result.recall_at_k == result.ndcg_at_k == 0
    assert result.mrr == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    "ranking,labels,k",
    [
        (["a", "a"], {"a": 1}, 2),
        (["a"], {"a": -1}, 1),
        (["a"], {"a": 4}, 1),
        (["a"], {"a": True}, 1),
        (["a"], {"a": 1}, 0),
        (["a"], {"a": 1}, True),
        (["a"], {"a": 1}, 1.5),
        (["a"], {"a": 1}, 20_001),
        ([""], {}, 1),
    ],
)
def test_invalid_metrics_inputs_are_rejected(ranking, labels, k):
    with pytest.raises(MatchingError):
        retrieval_metrics(ranking, labels, k=k)


def test_metrics_are_deterministic():
    assert retrieval_metrics(["a"], {"a": 3}, k=1) == retrieval_metrics(["a"], {"a": 3}, k=1)
