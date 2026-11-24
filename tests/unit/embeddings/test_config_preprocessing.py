import subprocess
import unicodedata

import pytest
from pydantic import ValidationError

from careermatch.matching.embeddings import EmbeddingConfig, EmbeddingError
from careermatch.matching.embeddings.preprocessing import prepare_semantic_text


def test_defaults_are_fixed_reviewed_e5_policy():
    config = EmbeddingConfig()
    assert config.model_name == "intfloat/multilingual-e5-small"
    assert len(config.model_revision) == 40
    assert config.embedding_dimension == 384
    assert config.max_sequence_length == 512
    assert config.chunk_token_limit == 384
    assert config.chunk_overlap_tokens == 32
    assert config.batch_size == 16 and config.device == "cpu"


@pytest.mark.parametrize(
    "values",
    [
        {"batch_size": 0},
        {"embedding_dimension": 384.0},
        {"normalize_embeddings": 1},
        {"batch_size": True},
        {"embedding_dimension": 768},
        {"model_revision": "main"},
        {"model_name": "another/model"},
        {"device": "auto"},
        {"normalize_embeddings": False},
        {"chunk_token_limit": 0},
        {"chunk_token_limit": 509},
        {"chunk_overlap_tokens": -1},
        {"chunk_token_limit": 8, "chunk_overlap_tokens": 8},
        {"max_sequence_length": 100},
        {"max_chunks_per_document": 0},
        {"max_total_chunks": 1},
        {"max_jobs": 0},
        {"max_text_characters": 0},
        {"max_total_characters": 50},
        {"cache_capacity": 0},
        {"cpu_threads": 0},
    ],
)
def test_invalid_configuration(values):
    with pytest.raises(ValidationError):
        EmbeddingConfig(**values)


@pytest.mark.parametrize(
    "text",
    [
        "English Python C++ C# .NET Node.js\nBackend Developer",
        "Türkçe İŞ geliştirme\nPython ve FastAPI deneyimi",
    ],
)
def test_case_punctuation_and_structure_are_preserved(text):
    assert prepare_semantic_text(text) == text
    assert unicodedata.is_normalized(
        "NFC", prepare_semantic_text(unicodedata.normalize("NFD", text))
    )


def test_contact_redaction_and_whitespace():
    value = prepare_semantic_text(
        "Email: synthetic@example.invalid\nURL https://example.invalid\n"
        "+90 555 000 0000\x00\n\nPython\t  FastAPI"
    )
    assert "example.invalid" not in value and "555" not in value
    assert "Python FastAPI" in value


@pytest.mark.parametrize("value", ["", "  ", "12345", "synthetic@example.invalid", None, b"Python"])
def test_empty_or_invalid_input_fails_safely(value):
    with pytest.raises(EmbeddingError) as error:
        prepare_semantic_text(value)
    assert "synthetic@" not in str(error.value)


@pytest.mark.parametrize(
    "value", ["query: Python", "passage: Python", "QUERY: query: passage: Python"]
)
def test_existing_prefixes_are_removed_before_correct_role_is_applied(value):
    assert prepare_semantic_text(value) == "Python"


def test_text_limit():
    with pytest.raises(EmbeddingError):
        prepare_semantic_text("Python", max_characters=5)


def test_ordinary_import_does_not_import_torch_or_sentence_transformers():
    result = subprocess.run(
        [
            __import__("sys").executable,
            "-c",
            "import sys; import careermatch.matching; import careermatch.matching.embeddings; "
            "assert 'torch' not in sys.modules; assert 'sentence_transformers' not in sys.modules",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
