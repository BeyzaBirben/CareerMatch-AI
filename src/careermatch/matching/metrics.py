import math
from collections.abc import Mapping, Sequence

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import UnitScore
from careermatch.matching.exceptions import MatchingError, MatchingErrorCode


class RetrievalMetrics(ContractModel):
    precision_at_k: UnitScore
    recall_at_k: UnitScore
    mrr: UnitScore
    ndcg_at_k: UnitScore


def retrieval_metrics(
    ranking: Sequence[str],
    relevance: Mapping[str, int],
    *,
    k: int,
) -> RetrievalMetrics:
    if (
        type(k) is not int
        or k < 1
        or k > 20_000
        or not isinstance(ranking, (tuple, list))
        or not isinstance(relevance, Mapping)
        or any(not isinstance(value, str) or not value for value in ranking)
        or len(set(ranking)) != len(ranking)
        or any(
            not isinstance(key, str) or not key or type(grade) is not int or not 0 <= grade <= 3
            for key, grade in relevance.items()
        )
    ):
        raise MatchingError(MatchingErrorCode.INVALID_EVALUATION)
    relevant = {identifier for identifier, grade in relevance.items() if grade > 0}
    top = ranking[:k]
    hits = len(set(top) & relevant)
    reciprocal = next(
        (1.0 / rank for rank, identifier in enumerate(ranking, 1) if identifier in relevant), 0.0
    )
    dcg = sum(
        (2 ** relevance.get(identifier, 0) - 1) / math.log2(rank + 1)
        for rank, identifier in enumerate(top, 1)
    )
    ideal = sum(
        (2**grade - 1) / math.log2(rank + 1)
        for rank, grade in enumerate(sorted(relevance.values(), reverse=True)[:k], 1)
    )
    return RetrievalMetrics(
        precision_at_k=hits / k,
        recall_at_k=hits / len(relevant) if relevant else 0.0,
        mrr=reciprocal,
        ndcg_at_k=min(dcg / ideal, 1.0) if ideal else 0.0,
    )
