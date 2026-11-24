import numpy as np
import pytest

from careermatch.matching.embeddings import EmbeddingConfig, EmbeddingError, SemanticEncoder
from careermatch.matching.embeddings.encoder import unit_vectors
from careermatch.schemas import CandidateProfile


def test_query_and_passage_inputs_are_really_sent_to_backend(
    encoder, semantic_backend, job_factory
):
    candidate = CandidateProfile(
        source_file_type="pdf",
        clean_text="query: Python C++\nFastAPI",
        confirmed_skills=["Java"],
        target_roles=["Data Analyst"],
    )
    document = encoder.encode_candidate(candidate)
    encoder.encode_jobs([job_factory("one", title="passage: Backend", description="C# .NET")])
    assert semantic_backend.calls[0] == ("query: Python C++\nFastAPI",)
    assert semantic_backend.calls[1] == ("passage: Backend C# .NET",)
    assert candidate.clean_text == "query: Python C++\nFastAPI"
    assert document.vector.shape == (384,) and document.vector.dtype == np.float32
    assert np.linalg.norm(document.vector) == pytest.approx(1.0)
    assert "vector=" not in repr(document)


@pytest.mark.parametrize("mode", ["nan", "infinite", "zero", "shape", "integer"])
def test_invalid_backend_vectors_are_rejected(mode, semantic_backend):
    semantic_backend.mode = mode
    with pytest.raises(EmbeddingError):
        SemanticEncoder(backend=semantic_backend).encode_candidate("Python")


@pytest.mark.parametrize(
    "field,value",
    [
        ("embedding_dimension", 12),
        ("model_revision", "b" * 40),
        ("max_sequence_length", 128),
    ],
)
def test_incompatible_backend(field, value, semantic_backend):
    setattr(semantic_backend, field, value)
    with pytest.raises(EmbeddingError):
        SemanticEncoder(backend=semantic_backend)


def test_normalized_mean_pooling_uses_all_chunks(semantic_backend):
    first, second = np.zeros(384, dtype=np.float32), np.zeros(384, dtype=np.float32)
    first[0] = 2
    second[1] = 3
    semantic_backend.provided_vectors = np.stack([first, second])
    encoder = SemanticEncoder(
        EmbeddingConfig(chunk_token_limit=4, chunk_overlap_tokens=0), backend=semantic_backend
    )
    document = encoder.encode_candidate("zero one two three four five")
    assert document.chunk_count == 2
    expected = np.zeros(384)
    expected[:2] = 1 / np.sqrt(2)
    np.testing.assert_allclose(document.vector, expected, atol=1e-6)


def test_canceling_chunk_mean_does_not_produce_arbitrary_matches(semantic_backend):
    vector = np.zeros(384, dtype=np.float32)
    vector[0] = 1
    semantic_backend.provided_vectors = np.stack([vector, -vector])
    encoder = SemanticEncoder(
        EmbeddingConfig(chunk_token_limit=4, chunk_overlap_tokens=0), backend=semantic_backend
    )
    with pytest.raises(EmbeddingError):
        encoder.encode_candidate("zero one two three four five")


def test_batching_preserves_input_order_and_respects_batch_size(semantic_backend, job_factory):
    config = EmbeddingConfig(batch_size=2)
    encoder = SemanticEncoder(config, backend=semantic_backend)
    jobs = [job_factory(str(i), title="Title" + str(i), description="Python") for i in range(5)]
    docs = encoder.encode_jobs(jobs)
    assert [len(batch) for batch in semantic_backend.calls] == [2, 2, 1]
    assert len(docs) == len(jobs)
    assert [text for batch in semantic_backend.calls for text in batch] == [
        "passage: " + job.title + " " + job.description for job in jobs
    ]


def test_candidate_encoding_never_uses_job_cache(encoder):
    before = encoder.cache.statistics()
    first = encoder.encode_candidate("Python")
    second = encoder.encode_candidate("Python")
    np.testing.assert_array_equal(first.vector, second.vector)
    assert encoder.cache.statistics() == before


def test_total_job_text_and_chunk_budgets(semantic_backend, job_factory):
    small = SemanticEncoder(
        EmbeddingConfig(max_text_characters=10, max_total_characters=10), backend=semantic_backend
    )
    with pytest.raises(EmbeddingError):
        small.encode_jobs([job_factory("one")])
    chunks = SemanticEncoder(
        EmbeddingConfig(
            max_chunks_per_document=1,
            max_total_chunks=1,
        ),
        backend=semantic_backend,
    )
    with pytest.raises(EmbeddingError):
        chunks.encode_jobs([job_factory("one"), job_factory("two")])


def test_no_jobs_is_an_empty_output(encoder):
    assert encoder.encode_jobs([]) == ()


def test_float64_backend_values_are_normalized_as_float32():
    values = np.ones((2, 384), dtype=np.float64)
    result = unit_vectors(values, rows=2)
    assert result.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(result, axis=1), [1, 1], atol=1e-6)
