import csv
import json
from pathlib import Path

import pytest

from careermatch.data.audit import audit_dataset, near_duplicates, summarize
from careermatch.data.embeddings import inspect_embeddings, inspect_vector
from careermatch.data.loader import FILES, REQUIRED_COLUMNS

pytestmark = pytest.mark.usefixtures("offline_network")


def test_profile_quality_counts(dataset_dir: Path) -> None:
    result = audit_dataset(dataset_dir, source_kind="synthetic", expected_dimension=3)
    candidates = result["candidates"]
    assert candidates["records"] == 4
    assert candidates["unique_ids"] == 3
    assert candidates["duplicate_ids"]["extra_duplicate_rows"] == 1
    assert candidates["empty_texts"] == 1
    assert candidates["duplicate_normalized_texts"]["extra_duplicate_rows"] == 1
    assert candidates["experience"]["invalid_numeric"] == 1
    assert candidates["experience"]["non_finite"] == 1
    assert candidates["experience"]["out_of_bounds"] == 1
    assert candidates["category_distribution"]["OTHER_REDACTED"] == 1
    assert candidates["skills"]["malformed_or_non_list"] == 1
    assert candidates["pii_indicators"]["rows_with_email_like_text"] == 2
    assert result["jobs"]["duplicate_normalized_texts"]["extra_duplicate_rows"] == 1
    assert result["jobs"]["skills"]["invalid_items"] == 1
    assert result["jobs"]["empty_titles"] == 1


def test_reference_pair_and_rank_checks(dataset_dir: Path) -> None:
    matches = audit_dataset(dataset_dir, source_kind="synthetic")["matches"]
    assert matches["duplicate_pairs"]["extra_duplicate_rows"] == 1
    assert matches["pairs_with_conflicting_final_scores"] == 1
    assert matches["dangling_candidate_reference_rows"] == 1
    assert matches["dangling_job_reference_rows"] == 1
    assert matches["missing_candidate_ids"] == 1
    assert matches["duplicate_candidate_ranks"]["extra_duplicate_rows"] == 1
    assert matches["adjacent_rank_score_inversions"] == 1
    assert matches["rank"]["out_of_bounds"] == 1
    assert matches["rank"]["invalid_numeric"] == 1
    assert matches["scores"]["final_score"]["out_of_bounds"] == 1
    assert matches["scores"]["final_score"]["invalid_numeric"] == 1
    assert matches["scores"]["final_score"]["non_finite"] == 1


def test_observed_labels_and_score_relationships(dataset_dir: Path) -> None:
    matches = audit_dataset(dataset_dir, source_kind="synthetic")["matches"]
    assert matches["label_distribution"] == {
        "weak_positive": 3,
        "medium_positive": 2,
        "strong_positive": 1,
        "OTHER_REDACTED": 1,
    }
    assert not matches["only_known_positive_labels_observed"]
    assert not matches["known_negative_labels_observed"]
    assert matches["score_relationships"]["formula_verified"] is False
    assert matches["score_relationships"]["component_correlations"]["semantic_score"][
        "pearson"
    ] == pytest.approx(1)
    assert matches["candidates_in_multiple_rows"] == 1
    assert matches["jobs_in_multiple_rows"] >= 1


def test_missing_columns_are_unavailable_not_zero(dataset_dir: Path) -> None:
    result = audit_dataset(dataset_dir, source_kind="synthetic")
    assert result["matches"]["scores"].get("education_score") is None
    embedding = next(
        column for column in result["candidates"]["columns"] if column["name"] == "embedding"
    )
    assert embedding["missing_blank_values"] is None


def test_header_only_datasets_are_safe(tmp_path: Path) -> None:
    for name in FILES:
        with (tmp_path / name).open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle).writerow(sorted(REQUIRED_COLUMNS[name]))
    result = audit_dataset(tmp_path, source_kind="synthetic")
    assert result["candidates"]["records"] == 0
    assert result["matches"]["majority_label_fraction"] is None
    assert not result["matches"]["only_known_positive_labels_observed"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    ("value", "status"),
    [
        ("", "missing"),
        ("[1, 2, 3]", "valid"),
        ("[1, 2]", "dimension_mismatch"),
        ("[NaN, 0, 1]", "non_finite"),
        ("[Infinity, 0, 1]", "non_finite"),
        ('["1", 2, 3]', "non_numeric"),
        ("[true, 2, 3]", "non_numeric"),
        ("[[1], 2, 3]", "non_numeric"),
        ("{}", "not_a_list"),
        ("broken", "malformed"),
        ("[1, 2, 3,]", "valid"),
        ("[]", "dimension_mismatch"),
    ],
)
def test_embedding_validation(value: str, status: str) -> None:
    assert inspect_vector(value, 3)["status"] == status


def test_embedding_expression_is_never_executed(tmp_path: Path) -> None:
    marker = tmp_path / "owned"
    expression = f"__import__('pathlib').Path({str(marker)!r}).touch()"
    assert inspect_vector(expression)["status"] == "malformed"
    assert not marker.exists()


def test_embedding_sample_is_bounded(dataset_dir: Path) -> None:
    result = inspect_embeddings(dataset_dir / "cv.csv", sample_size=1, expected_dimension=3)
    assert result["sampled_rows"] == 1
    assert result["statuses"] == {"valid": 1}
    assert result["full_column_validated"] is False
    assert inspect_embeddings(dataset_dir / "cv.csv", sample_size=0)["sampled_rows"] == 0


def test_full_fixture_sample_reports_each_problem(dataset_dir: Path) -> None:
    result = inspect_embeddings(dataset_dir / "cv.csv", expected_dimension=3)
    assert result["statuses"] == {
        "valid": 1,
        "non_finite": 1,
        "malformed": 1,
        "dimension_mismatch": 1,
    }
    assert result["model_identity"] == "unverified"


def test_near_duplicate_scan_has_explicit_budget() -> None:
    base = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu"
    result = near_duplicates([base, base + " nu", base + " xi"], max_comparisons=1)
    assert result["near_duplicate_pairs"] == 1
    assert result["truncated"] is True
    assert result["eligible_pairs_compared"] == 1


def test_aggregates_do_not_leak_raw_values(dataset_dir: Path) -> None:
    serialized = json.dumps(audit_dataset(dataset_dir, source_kind="synthetic"))
    for sentinel in (
        "PRIVATE_SYNTHETIC",
        "fixture@example.invalid",
        "candidate_001",
        "private-label@example.invalid",
    ):
        assert sentinel not in serialized


def test_summary_handles_extreme_finite_values() -> None:
    json.dumps(summarize([1e308, 1e308]), allow_nan=False)


@pytest.mark.parametrize(
    "options",
    [
        {"sample_size": -1},
        {"expected_dimension": 0},
        {"source_kind": "untrusted"},
        {"revision": "main"},
    ],
)
def test_invalid_audit_options_are_rejected(dataset_dir: Path, options: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        audit_dataset(dataset_dir, **options)


def test_positive_only_and_negative_presence_are_observed_separately(dataset_dir: Path) -> None:
    path = dataset_dir / "matches.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames
        rows = list(reader)
    for row in rows:
        row["label_strength"] = "weak_positive"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    result = audit_dataset(dataset_dir, source_kind="synthetic")["matches"]
    assert result["only_known_positive_labels_observed"] is True
    assert result["majority_label_fraction"] == 1
    rows[0]["label_strength"] = "negative"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    result = audit_dataset(dataset_dir, source_kind="synthetic")["matches"]
    assert result["known_negative_labels_observed"] is True
    assert result["only_known_positive_labels_observed"] is False
