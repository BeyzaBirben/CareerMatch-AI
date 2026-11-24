import pytest

from careermatch.matching.embeddings import EmbeddingConfig, EmbeddingError, EmbeddingErrorCode
from careermatch.matching.embeddings.chunking import chunk_document


def config(**values):
    return EmbeddingConfig(chunk_token_limit=8, chunk_overlap_tokens=2, **values)


@pytest.mark.parametrize("kind", ["query", "passage"])
def test_short_text_has_correct_prefix_and_token_counts(kind, semantic_backend):
    chunks = chunk_document("Python FastAPI", semantic_backend.tokenizer, config(), kind=kind)
    assert chunks.inputs == (kind + ": Python FastAPI",)
    assert chunks.token_counts == (6,)
    assert "Python" not in repr(chunks)


def test_exactly_fitting_limit(semantic_backend):
    selected = EmbeddingConfig(max_sequence_length=16, chunk_token_limit=12, chunk_overlap_tokens=2)
    chunks = chunk_document(
        " ".join("word" + str(i) for i in range(12)),
        semantic_backend.tokenizer,
        selected,
        kind="query",
    )
    assert len(chunks.inputs) == 1
    assert chunks.token_counts == (16,)


@pytest.mark.parametrize(
    "text",
    [
        " ".join("word" + str(i) for i in range(50)),
        "\n".join("Türkçe" + str(i) + " Python FastAPI." for i in range(10)),
    ],
)
def test_long_content_is_preserved_with_overlap(text, semantic_backend):
    chunks = chunk_document(text, semantic_backend.tokenizer, config(), kind="query")
    assert len(chunks.inputs) > 1
    assert len(chunks.inputs) == len(set(chunks.inputs))
    original_tokens = {
        text[a:b]
        for a, b in semantic_backend.tokenizer(
            text, add_special_tokens=False, return_offsets_mapping=True
        )["offset_mapping"]
    }
    joined = " ".join(chunks.inputs)
    assert all(token in joined for token in original_tokens)
    assert all(size <= 512 for size in chunks.token_counts)
    assert chunks == chunk_document(text, semantic_backend.tokenizer, config(), kind="query")


def test_overlap_and_no_unnecessary_duplicate_prefix(semantic_backend):
    chunks = chunk_document(
        "query: zero one two three four five six seven eight nine",
        semantic_backend.tokenizer,
        EmbeddingConfig(chunk_token_limit=4, chunk_overlap_tokens=1),
        kind="passage",
    )
    assert chunks.inputs == (
        "passage: zero one two three",
        "passage: three four five six",
        "passage: six seven eight nine",
    )


def test_runtime_special_token_overhead_is_checked(semantic_backend):
    semantic_backend.tokenizer.special_tokens = 10
    with pytest.raises(EmbeddingError) as error:
        chunk_document(
            "Python",
            semantic_backend.tokenizer,
            EmbeddingConfig(max_sequence_length=16, chunk_token_limit=12, chunk_overlap_tokens=2),
            kind="query",
        )
    assert error.value.code == EmbeddingErrorCode.INVALID_CONFIG


@pytest.mark.parametrize(
    "values,text",
    [
        ({"max_chunks_per_document": 1}, " ".join("w" + str(i) for i in range(30))),
        ({"max_text_characters": 10}, "Python FastAPI PostgreSQL"),
    ],
)
def test_limits_raise_instead_of_silently_truncating(values, text, semantic_backend):
    with pytest.raises(EmbeddingError) as error:
        chunk_document(text, semantic_backend.tokenizer, config(**values), kind="query")
    assert error.value.code == EmbeddingErrorCode.RESOURCE_LIMIT


def test_empty_tokenizer_output_is_rejected():
    with pytest.raises(EmbeddingError):
        chunk_document(
            "Python",
            lambda text, **kwargs: {"input_ids": [], "offset_mapping": []},
            EmbeddingConfig(),
            kind="query",
        )
