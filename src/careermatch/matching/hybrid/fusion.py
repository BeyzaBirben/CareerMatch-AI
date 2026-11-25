from collections.abc import Sequence
from itertools import groupby

from careermatch.matching.embeddings.models import SemanticMatch
from careermatch.matching.hybrid.config import HybridRankingConfig
from careermatch.matching.hybrid.models import RetrievalComponent
from careermatch.matching.models import BaselineMatch, MatchWarning


def average_ranks(scores: dict[str, float]) -> dict[str, float]:
    ordered = sorted(scores, key=lambda identity: (-scores[identity], identity))
    result = {}
    first = 1
    for _, group in groupby(ordered, key=scores.__getitem__):
        tied = list(group)
        average = first + (len(tied) - 1) / 2
        result.update(dict.fromkeys(tied, average))
        first += len(tied)
    return result


def fuse(
    lexical: Sequence[BaselineMatch],
    semantic: Sequence[SemanticMatch],
    config: HybridRankingConfig,
) -> dict[str, RetrievalComponent]:
    left = {row.job_identity: row.cosine_similarity for row in lexical}
    right = {row.job_identity: row.raw_cosine_similarity for row in semantic}
    if left.keys() != right.keys() or len(left) != len(lexical) or len(right) != len(semantic):
        raise ValueError("Retrieval channels must cover identical unique identities.")
    zero = any(MatchWarning.CANDIDATE_ZERO_VECTOR in row.warnings for row in lexical)
    lex_available = not zero and len(set(left.values())) > 1
    sem_available = len(set(right.values())) > 1
    lex_weight = config.lexical if lex_available else 0.0
    sem_weight = config.semantic if sem_available else 0.0
    total = lex_weight + sem_weight
    if total:
        lex_weight, sem_weight = lex_weight / total, sem_weight / total
    lr, sr = average_ranks(left), average_ranks(right)
    original_left = {row.job_identity: row.rank for row in lexical}
    original_right = {row.job_identity: row.rank for row in semantic}
    result = {}
    for key in left:
        contribution = lex_weight / (config.rrf_k + lr[key]) if left[key] > 0 else 0.0
        contribution += sem_weight / (config.rrf_k + sr[key])
        warnings = []
        if not lex_available:
            warnings.append("LEXICAL_CHANNEL_UNINFORMATIVE")
        if not sem_available:
            warnings.append("SEMANTIC_CHANNEL_UNINFORMATIVE")
        if left[key] == 0:
            warnings.append("NO_LEXICAL_OVERLAP")
        result[key] = RetrievalComponent(
            lexical=left[key],
            semantic=right[key],
            normalized_semantic=(1 + right[key]) / 2,
            lexical_rank=original_left[key],
            semantic_rank=original_right[key],
            lexical_tied_rank=lr[key],
            semantic_tied_rank=sr[key],
            lexical_weight=lex_weight,
            semantic_weight=sem_weight,
            score=min(1.0, contribution * (config.rrf_k + 1)) if total else None,
            warnings=warnings,
        )
    return result
