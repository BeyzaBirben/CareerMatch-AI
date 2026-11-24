from dataclasses import replace

import numpy as np
import pytest

from careermatch.matching.embeddings import (
    EmbeddingConfig,
    EmbeddingError,
    JobEmbeddingCache,
    SemanticEncoder,
    SemanticWarning,
    build_semantic_job_index,
    rank_semantic_job_index,
    rank_semantic_jobs,
    semantic_cosine_scores,
)


@pytest.mark.parametrize("value,expected", [(1, 1), (0, 0), (-1, -1)])
def test_identical_orthogonal_and_opposite_vectors(value, expected):
    candidate = np.zeros(384, dtype=np.float32)
    candidate[0] = 1
    job = np.zeros(384, dtype=np.float32)
    job[0 if value else 1] = value if value else 1
    scores = semantic_cosine_scores(candidate, job[None, :])
    assert scores[0] == pytest.approx(expected)


@pytest.mark.parametrize("bad", ["zero", "nan", "shape", "unnormalized"])
def test_invalid_similarity_vectors(bad):
    candidate = np.zeros(384, dtype=np.float32)
    candidate[0] = 1
    jobs = candidate[None, :].copy()
    if bad == "zero":
        candidate[:] = 0
    elif bad == "nan":
        jobs[:] = np.nan
    elif bad == "shape":
        jobs = jobs[:, :12]
    else:
        jobs *= 10
    with pytest.raises(EmbeddingError):
        semantic_cosine_scores(candidate, jobs)


def test_negative_raw_score_has_explicit_affine_conversion(encoder, job_factory, monkeypatch):
    vector = np.zeros(384, dtype=np.float32)
    vector[0] = 1
    index = build_semantic_job_index(encoder, [job_factory("opposite")])
    index = replace(index, matrix=(-vector)[None, :])
    from careermatch.matching.embeddings.cache import EncodedDocument

    monkeypatch.setattr(encoder, "encode_candidate", lambda candidate: EncodedDocument(vector, 1))
    result = rank_semantic_job_index(encoder, "Python", index)[0]
    assert result.raw_cosine_similarity == -1
    assert result.normalized_semantic_score == 0
    ranked = result.to_ranked_job()
    assert ranked.semantic_score == ranked.final_score == 0
    assert ranked.skill_score is ranked.experience_score is ranked.role_score is None
    assert ranked.matched_skills == ranked.missing_skills == ()
    assert "SEMANTIC_MATCH_ONLY" in ranked.reason_codes


def test_rank_order_ties_top_k_and_index_reuse(encoder, job_factory, semantic_backend):
    jobs = [job_factory("z"), job_factory("a"), job_factory("artist", "Artist", "Ceramic pottery")]
    index = build_semantic_job_index(encoder, jobs)
    calls = len(semantic_backend.calls)
    first = rank_semantic_job_index(encoder, "Python FastAPI", index, top_k=2)
    second = rank_semantic_job_index(encoder, "Python FastAPI", index, top_k=2)
    assert first == second
    assert [result.job.external_id for result in first] == ["a", "z"]
    assert [result.rank for result in first] == [1, 2]
    assert len(semantic_backend.calls) == calls + 2
    assert not index.matrix.flags.writeable


@pytest.mark.parametrize("top_k", [0, -1, True, 1.5, 5001])
def test_invalid_top_k(top_k, encoder, job_factory):
    with pytest.raises(EmbeddingError):
        rank_semantic_jobs(encoder, "Python", [job_factory("one")], top_k=top_k)


def test_no_jobs_duplicate_identities_and_index_mismatch(encoder, job_factory):
    assert rank_semantic_jobs(encoder, "Python", []) == ()
    with pytest.raises(EmbeddingError):
        build_semantic_job_index(encoder, [job_factory("one"), job_factory("one")])
    index = build_semantic_job_index(encoder, [job_factory("one")])
    for forged in (
        replace(index, model_id="0" * 64),
        replace(index, model_revision="b" * 40),
        replace(index, representation_fingerprint="x"),
        replace(index, matrix=np.zeros((1, 12))),
    ):
        with pytest.raises(EmbeddingError):
            rank_semantic_job_index(encoder, "Python", forged)


@pytest.mark.parametrize("state", ["demo", "dataset", "cached", "live"])
def test_source_metadata_and_title_only_quality_are_preserved(state, encoder, job_factory):
    job = job_factory("one", description="", state=state)
    result = rank_semantic_jobs(encoder, "Python Backend", [job])[0]
    assert result.job == job
    assert result.job.source_state == state
    assert result.job.posted_at is None
    assert result.job.url == job.url
    assert SemanticWarning.TITLE_ONLY in result.warnings


def test_cache_hit_and_changed_job_invalidation(encoder, job_factory, semantic_backend):
    job = job_factory("one")
    first = encoder.encode_jobs([job])
    calls = len(semantic_backend.calls)
    second = encoder.encode_jobs([job])
    assert len(semantic_backend.calls) == calls
    np.testing.assert_array_equal(first[0].vector, second[0].vector)
    from careermatch.schemas import CanonicalJob

    changed = CanonicalJob.model_validate({**job.model_dump(), "description": "Java Spring Boot"})
    encoder.encode_jobs([changed])
    assert len(semantic_backend.calls) == calls + 1
    assert encoder.cache.statistics()["hits"] == 1


@pytest.mark.parametrize(
    "settings",
    [
        {"model_revision": "b" * 40},
        {"chunk_token_limit": 256},
        {"chunk_overlap_tokens": 16},
        {"batch_size": 8},
    ],
)
def test_configuration_changes_do_not_reuse_incompatible_cache(
    settings, semantic_backend, job_factory
):
    cache = JobEmbeddingCache()
    encoder = SemanticEncoder(backend=semantic_backend, cache=cache)
    encoder.encode_jobs([job_factory("one")])
    other_backend = type(semantic_backend)()
    if "model_revision" in settings:
        other_backend.model_revision = settings["model_revision"]
    other = SemanticEncoder(EmbeddingConfig(**settings), backend=other_backend, cache=cache)
    other.encode_jobs([job_factory("one")])
    assert len(other_backend.calls) == 1
    assert cache.statistics()["hits"] == 0


def test_lru_eviction_is_bounded_and_deterministic(semantic_backend, job_factory):
    cache = JobEmbeddingCache(2)
    encoder = SemanticEncoder(backend=semantic_backend, cache=cache)
    encoder.encode_jobs([job_factory("one"), job_factory("two")])
    encoder.encode_jobs([job_factory("one")])
    encoder.encode_jobs([job_factory("three")])
    previous = cache.statistics()
    encoder.encode_jobs([job_factory("two")])
    assert len(cache) == 2
    assert cache.statistics()["misses"] == previous["misses"] + 1


def test_incompatible_cache_entry_is_discarded(encoder, job_factory):
    encoder.encode_jobs([job_factory("one")])
    key = next(iter(encoder.cache._entries))
    identifier, document = encoder.cache._entries[key]
    encoder.cache._entries[key] = ("wrong_model", document)
    assert encoder.cache.get(key, model_id=identifier, dimension=384) is None
    assert len(encoder.cache) == 0


def test_cache_can_be_disabled(semantic_backend, job_factory):
    encoder = SemanticEncoder(EmbeddingConfig(cache_enabled=False), backend=semantic_backend)
    encoder.encode_jobs([job_factory("one")])
    encoder.encode_jobs([job_factory("one")])
    assert len(semantic_backend.calls) == 2
    assert len(encoder.cache) == 0


def test_long_document_warning_is_actual_chunking(semantic_backend, job_factory):
    encoder = SemanticEncoder(
        EmbeddingConfig(chunk_token_limit=8, chunk_overlap_tokens=2), backend=semantic_backend
    )
    text = " ".join("word" + str(i) for i in range(20))
    result = rank_semantic_jobs(encoder, text, [job_factory("one")])[0]
    assert SemanticWarning.LONG_DOCUMENT in result.warnings
