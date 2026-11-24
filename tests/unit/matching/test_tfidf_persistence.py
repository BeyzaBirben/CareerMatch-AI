import hashlib
import json
import subprocess

import numpy as np
import pytest

from careermatch.matching import (
    MatchingError,
    MatchingErrorCode,
    load_baseline,
    rank_jobs,
    save_baseline,
)
from careermatch.matching.tfidf_baseline import canonical_json, state_digest


def rewrite(path, change, *, update_id=True):
    payload = json.loads(path.read_text("utf-8"))
    change(payload["state"])
    if update_id:
        payload["state"]["metadata"]["model_id"] = state_digest(payload["state"])
    payload["sha256"] = hashlib.sha256(canonical_json(payload["state"])).hexdigest()
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_json_artifact_round_trip_preserves_vectors_and_ranking(baseline, job_factory, tmp_path):
    path = save_baseline(baseline, root=tmp_path)
    assert path.suffix == ".json"
    restored = load_baseline(path, trusted_root=tmp_path)
    assert restored.metadata == baseline.metadata
    np.testing.assert_allclose(
        restored.transform(["Python", ".NET C++"]).toarray(),
        baseline.transform(["Python", ".NET C++"]).toarray(),
    )
    jobs = [job_factory("one")]
    assert rank_jobs(restored, "Python", jobs) == rank_jobs(baseline, "Python", jobs)


def test_existing_artifact_is_not_overwritten(baseline, tmp_path):
    path = save_baseline(baseline, root=tmp_path)
    original = path.read_bytes()
    with pytest.raises(MatchingError) as error:
        save_baseline(baseline, root=tmp_path)
    assert error.value.code == MatchingErrorCode.ARTIFACT_EXISTS
    assert path.read_bytes() == original


def test_query_cv_content_is_not_persisted(baseline, tmp_path):
    baseline.transform(["PRIVATE_SENTINEL private@example.invalid +90 555 000 0000"])
    artifact = save_baseline(baseline, root=tmp_path).read_text("utf-8")
    assert "PRIVATE_SENTINEL" not in artifact
    assert "private@example" not in artifact
    assert "555 000" not in artifact
    assert '"documents"' not in artifact
    assert '"candidate"' not in artifact


def test_missing_artifact_is_safe(tmp_path):
    with pytest.raises(MatchingError) as error:
        load_baseline(tmp_path / "PRIVATE_SENTINEL.json", trusted_root=tmp_path)
    assert error.value.code == MatchingErrorCode.ARTIFACT_UNAVAILABLE
    assert "PRIVATE_SENTINEL" not in str(error.value)


@pytest.mark.parametrize(
    "mutation",
    [
        "checksum",
        "model_id",
        "duplicate_terms",
        "bad_idf",
        "wrong_shape",
        "empty_vocab",
        "bad_size",
        "unknown_field",
        "invalid_config",
        "bad_count",
        "invalid_json",
    ],
)
def test_corrupted_artifact_rejected(mutation, baseline, tmp_path):
    path = save_baseline(baseline, root=tmp_path)
    if mutation == "invalid_json":
        path.write_text("PRIVATE_SENTINEL", encoding="utf-8")
    elif mutation == "checksum":
        payload = json.loads(path.read_text("utf-8"))
        payload["sha256"] = "0" * 64
        path.write_text(json.dumps(payload), encoding="utf-8")
    else:

        def change(state):
            if mutation == "model_id":
                state["metadata"]["model_id"] = "0" * 64
            elif mutation == "duplicate_terms":
                state["vocabulary"][1] = state["vocabulary"][0]
            elif mutation == "bad_idf":
                state["idf"][0] = -1
            elif mutation == "wrong_shape":
                state["idf"] = [1.0]
            elif mutation == "empty_vocab":
                state["vocabulary"] = []
            elif mutation == "bad_size":
                state["metadata"]["vocabulary_size"] = 100_001
            elif mutation == "unknown_field":
                state["private_field"] = "PRIVATE_SENTINEL"
            elif mutation == "invalid_config":
                state["config"]["max_features"] = 0
            elif mutation == "bad_count":
                state["metadata"]["corpus"]["nonempty_document_count"] = 500

        rewrite(path, change, update_id=mutation != "model_id")
    with pytest.raises(MatchingError) as error:
        load_baseline(path, trusted_root=tmp_path)
    assert "PRIVATE_SENTINEL" not in str(error.value)


@pytest.mark.parametrize(
    "field,value",
    [
        ("format_version", "9.0"),
        ("preprocessing_version", "future"),
        ("dependencies", {"scikit-learn": "0.0.0"}),
    ],
)
def test_incompatible_versions_rejected(field, value, baseline, tmp_path):
    path = save_baseline(baseline, root=tmp_path)
    rewrite(path, lambda state: state["metadata"].update({field: value}))
    with pytest.raises(MatchingError) as error:
        load_baseline(path, trusted_root=tmp_path)
    assert error.value.code == MatchingErrorCode.INCOMPATIBLE_VERSION


def test_outside_trusted_root_rejected(baseline, tmp_path):
    path = save_baseline(baseline, root=tmp_path)
    with pytest.raises(MatchingError) as error:
        load_baseline(path, trusted_root=tmp_path / "different")
    assert error.value.code == MatchingErrorCode.INVALID_ARTIFACT


def test_generated_artifact_location_is_ignored_by_git():
    result = subprocess.run(
        ["git", "check-ignore", "artifacts/tfidf/synthetic.json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "artifacts/tfidf/synthetic.json" in result.stdout.replace("\\", "/")


def test_artifact_size_limit_applies_before_writing(baseline, tmp_path, monkeypatch):
    import careermatch.matching.persistence as persistence

    monkeypatch.setattr(persistence, "MAX_ARTIFACT_BYTES", 100)
    with pytest.raises(MatchingError) as error:
        save_baseline(baseline, root=tmp_path)
    assert error.value.code == MatchingErrorCode.RESOURCE_LIMIT
    assert not list(tmp_path.iterdir())
