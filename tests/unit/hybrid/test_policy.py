import pytest
from pydantic import ValidationError

from careermatch.matching.embeddings.models import SemanticMatch
from careermatch.matching.hybrid import HybridRankingConfig, Weights
from careermatch.matching.hybrid.fusion import fuse
from careermatch.matching.hybrid.models import Components
from careermatch.matching.hybrid.scoring import combine
from careermatch.matching.models import BaselineMatch


@pytest.mark.parametrize(
    "options",
    [
        {"lexical": True},
        {"semantic": "0.6"},
        {"lexical": -0.1},
        {"required": 0.6},
        {"role": 1},
        {"positive": float("nan")},
        {"related": float("inf")},
        {"max_jobs": 0},
        {"max_returned": 1001},
        {"version": "unreviewed"},
        {"rrf_k": 0},
        {"rrf_k": 1.5},
        {"rrf_k": True},
        {"missing_policy": "perfect"},
        {"weights": {"retrieval": 0.1}},
        {"weights": {"skills": -0.3}},
    ],
)
def test_bad_configs(options):
    with pytest.raises(ValidationError):
        HybridRankingConfig(**options)


def channels(job, left, right, zero=False):
    jobs = [job(key=str(i)) for i in range(len(left))]
    lexical = [
        BaselineMatch(
            job=j,
            rank=i + 1,
            model_id="f" * 64,
            cosine_similarity=v,
            warnings=["CANDIDATE_ZERO_VECTOR"] if zero else [],
        )
        for i, (j, v) in enumerate(zip(jobs, left, strict=True))
    ]
    semantic = [
        SemanticMatch(
            job=j,
            rank=i + 1,
            model_id="e" * 64,
            model_revision="a" * 40,
            raw_cosine_similarity=v,
            normalized_semantic_score=(v + 1) / 2,
        )
        for i, (j, v) in enumerate(zip(jobs, right, strict=True))
    ]
    return lexical, semantic


def test_rrf_ties_alignment_and_overlap(job):
    lex, sem = channels(job, [0.9, 0.9, 0], [0.5, 0.8, 0.8])
    config = HybridRankingConfig()
    result = fuse(lex, list(reversed(sem)), config)
    a, b, c = [result[r.job_identity] for r in lex]
    assert (a.lexical_tied_rank, b.lexical_tied_rank, b.semantic_tied_rank) == (1.5, 1.5, 1.5)
    assert a.score == pytest.approx(11 * (0.4 / 11.5 + 0.6 / 13))
    assert c.score == pytest.approx(11 * 0.6 / 11.5)
    assert b.score > a.score > c.score
    assert result == fuse(list(reversed(lex)), sem, config)


@pytest.mark.parametrize(
    "lexical,semantic,zero,expected",
    [
        ([0, 0], [0.8, 0.9], True, (0, 1)),
        ([0.3, 0.3], [0.8, 0.9], False, (0, 1)),
        ([0.8, 0.1], [0.9, 0.9], False, (1, 0)),
        ([0, 0], [0.8, 0.8], True, (0, 0)),
        ([0.8, 0.3], [0.9, 0.4], False, (0.4, 0.6)),
    ],
)
def test_channel_availability(job, lexical, semantic, zero, expected):
    left, right = channels(job, lexical, semantic, zero)
    row = fuse(left, right, HybridRankingConfig())[left[0].job_identity]
    assert (row.lexical_weight, row.semantic_weight) == expected
    assert (row.score is None) == (expected == (0, 0))
    if expected == (0.4, 0.6):
        assert row.score == 1


def test_reject_partial_duplicate_and_unavailable(job, baseline):
    from careermatch.matching.hybrid import HybridRanker

    left, right = channels(job, [0, 0.5], [0.4, 0.8])
    for a, b in [(left, right[:1]), (left + left, right), (left, right + right), (left, [])]:
        with pytest.raises(ValueError):
            fuse(a, b, HybridRankingConfig())
    with pytest.raises(ValueError):
        HybridRanker(baseline, None)


@pytest.mark.parametrize(
    "values,result,coverage",
    [
        ((0.8, 0.5, 1.0, 0.0), 0.675, 1.0),
        ((1.0, None, None, None), 1.0, 0.5),
        ((None, None, None, None), None, 0.0),
        ((0.0, 0.0, None, None), 0.0, 0.85),
        ((None, None, 0.5, 1.0), 2 / 3, 0.15),
    ],
)
def test_scoring(values, result, coverage):
    parts = Components(**dict(zip(Weights.model_fields, values, strict=True)))
    score, available, effective = combine(parts, HybridRankingConfig())
    if result is None:
        assert score is None
    else:
        assert score == pytest.approx(result)
    assert available == pytest.approx(coverage)
    assert sum(effective.model_dump().values()) == pytest.approx(float(coverage > 0))


def test_neutral_policy_and_bounds():
    parts = Components(retrieval=1, skills=None, experience=None, role=None)
    assert combine(parts, HybridRankingConfig(missing_policy="neutral_half"))[0] == 0.75
    for bad in (-0.01, 1.01, float("inf"), True):
        with pytest.raises(ValidationError):
            Components(retrieval=bad, skills=None, experience=None, role=None)
