import numpy as np
import pytest
from pydantic import ValidationError
from scipy.sparse import csr_matrix

from careermatch.matching import (
    MatchingError,
    MatchingErrorCode,
    MatchingLimits,
    TfidfBaseline,
    TfidfConfig,
    TrainingCorpus,
)


def corpus(documents):
    return TrainingCorpus(
        corpus_id="synthetic_test",
        source="synthetic",
        split="train",
        approved=True,
        documents=documents,
    )


def test_fitted_model_is_sparse_reproducible_and_bounded(training):
    left, right = TfidfBaseline().fit(training), TfidfBaseline().fit(training)
    assert left.metadata == right.metadata
    assert left.metadata.corpus.document_count == len(training.documents)
    matrix = left.transform(["Python FastAPI", "C++ .NET", ""])
    assert isinstance(matrix, csr_matrix)
    assert matrix.shape == (3, left.metadata.vocabulary_size)
    assert np.isfinite(matrix.data).all()
    assert matrix.getrow(2).nnz == 0
    np.testing.assert_allclose(
        matrix.toarray(), right.transform(["Python FastAPI", "C++ .NET", ""]).toarray()
    )


def test_only_training_documents_determine_vocabulary_and_idf(baseline):
    vocabulary, idf = dict(baseline.vocabulary), baseline.idf
    identifier = baseline.metadata.model_id
    matrix = baseline.transform(["PrivateSentinel QuasarVector FluxCompiler"])
    assert matrix.nnz == 0
    assert "privatesentinel" not in baseline.vocabulary
    assert dict(baseline.vocabulary) == vocabulary
    assert baseline.metadata.model_id == identifier
    np.testing.assert_array_equal(baseline.idf, idf)


def test_inference_never_fits(baseline, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Inference must never refit.")

    monkeypatch.setattr(baseline._vectorizer, "fit", forbidden)
    monkeypatch.setattr(baseline._vectorizer, "fit_transform", forbidden)
    assert baseline.transform(["Python FastAPI"]).nnz > 0


def test_second_fit_is_explicitly_rejected(training):
    model = TfidfBaseline().fit(training)
    with pytest.raises(MatchingError) as error:
        model.fit(training)
    assert error.value.code == MatchingErrorCode.ALREADY_FITTED


@pytest.mark.parametrize("documents", [[""], ["  ", "\n"], ["123456", "!!!!!"]])
def test_empty_vocabulary_is_safe(documents):
    with pytest.raises(MatchingError) as error:
        TfidfBaseline().fit(corpus(documents))
    assert error.value.code == MatchingErrorCode.EMPTY_VOCABULARY


def test_empty_training_or_wrong_split_rejected():
    for values in [
        {"documents": []},
        {"documents": ["Python"], "split": "test"},
        {"documents": ["Python"], "approved": False},
    ]:
        with pytest.raises(ValidationError):
            TrainingCorpus.model_validate(
                {
                    "corpus_id": "synthetic",
                    "source": "synthetic",
                    "split": "train",
                    "approved": True,
                    **values,
                }
            )


@pytest.mark.parametrize(
    "config",
    [
        {"min_df": 0},
        {"min_df": True},
        {"max_df": 0.0},
        {"max_df": 1.1},
        {"max_features": 0},
        {"max_features": 100_001},
        {"max_features": True},
        {"ngram_range": [2, 1]},
        {"ngram_range": [1]},
        {"ngram_range": [1, 4]},
        {"sublinear_tf": 1},
        {"norm": "l1"},
        {"casing": "unknown"},
    ],
)
def test_invalid_configuration_is_rejected(config):
    with pytest.raises(MatchingError):
        TfidfBaseline(config)


def test_document_frequency_conflict_is_checked_against_training_size():
    with pytest.raises(MatchingError) as error:
        TfidfBaseline(TfidfConfig(min_df=3, max_df=1.0)).fit(corpus(["Python", "Docker"]))
    assert error.value.code == MatchingErrorCode.INVALID_CONFIG


def test_min_df_and_feature_cap_are_honored():
    model = TfidfBaseline(TfidfConfig(ngram_range=(1, 1), min_df=2, max_features=2))
    model.fit(corpus(["Python FastAPI", "Python Docker", "SQL Docker"]))
    assert set(model.vocabulary) == {"python", "docker"}
    assert len(model.vocabulary) == 2


def test_public_state_is_not_mutable(baseline):
    with pytest.raises(TypeError):
        baseline.vocabulary["PRIVATE_SENTINEL"] = 9
    copy = baseline.idf
    copy[:] = 999
    assert not np.array_equal(copy, baseline.idf)


@pytest.mark.parametrize("operation", ["transform", "metadata", "vocabulary", "export_state"])
def test_unfitted_model_fails_safely(operation):
    model = TfidfBaseline()
    with pytest.raises(MatchingError) as error:
        model.transform(["Python"]) if operation == "transform" else (
            model.export_state() if operation == "export_state" else getattr(model, operation)
        )
    assert error.value.code == MatchingErrorCode.NOT_FITTED


def test_malformed_state_is_rejected(training):
    model = TfidfBaseline().fit(training)
    model._vectorizer.idf_ = np.full(model.metadata.vocabulary_size, float("nan"))
    with pytest.raises(MatchingError) as error:
        model.transform(["PRIVATE_SENTINEL"])
    assert error.value.code == MatchingErrorCode.INVALID_STATE
    assert "PRIVATE_SENTINEL" not in str(error.value)


@pytest.mark.parametrize(
    "limits, documents",
    [
        ({"max_training_documents": 1}, ["Python", "Docker"]),
        ({"max_text_characters": 3}, ["Python"]),
        ({"max_total_characters": 8}, ["Python", "Docker"]),
    ],
)
def test_training_limits(limits, documents):
    with pytest.raises(MatchingError) as error:
        TfidfBaseline(limits=MatchingLimits(**limits)).fit(corpus(documents))
    assert error.value.code == MatchingErrorCode.RESOURCE_LIMIT


def test_inference_text_limits_apply():
    model = TfidfBaseline(limits=MatchingLimits(max_text_characters=10, max_jobs=2))
    model.fit(corpus(["Python", "Docker"]))
    for values in [["x" * 11], ["Python"] * 3, [None], "Python"]:
        with pytest.raises(MatchingError):
            model.transform(values)
    assert model.transform([]).shape == (0, model.metadata.vocabulary_size)


def test_training_text_is_not_serialized_or_represented():
    training = corpus(["SyntheticPrivateSentinel Python"])
    assert "SyntheticPrivateSentinel" not in training.model_dump_json() + repr(training)
