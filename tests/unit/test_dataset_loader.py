import csv
from pathlib import Path

import pytest

from careermatch.data.loader import DatasetLoadError, load_csv, load_dataset

pytestmark = pytest.mark.usefixtures("offline_network")


def test_loads_independent_schemas_and_preserves_ids(dataset_dir: Path) -> None:
    tables = load_dataset(dataset_dir)
    assert len(tables.candidates.rows) == 4
    assert len(tables.jobs.rows) == 3
    assert len(tables.matches.rows) == 7
    assert tables.jobs.rows[0]["job_id"] == "001"
    assert tables.matches.rows[0]["job_id"] == "001"
    assert "embedding" not in tables.candidates.rows[0]
    assert tables.candidates.excluded_columns == ("embedding",)


def test_embedding_retention_is_explicit(dataset_dir: Path) -> None:
    table = load_csv(dataset_dir / "cv.csv", include_embeddings=True)
    assert table.rows[0]["embedding"] == "[0.1, 0.2, 0.3]"


def test_missing_file_has_safe_error(tmp_path: Path) -> None:
    with pytest.raises(DatasetLoadError, match="missing"):
        load_csv(tmp_path / "cv.csv")


@pytest.mark.parametrize("content", ["", "\n", '"candidate_id","resume_text"\n"unterminated'])
def test_empty_or_malformed_csv_is_rejected(tmp_path: Path, content: str) -> None:
    path = tmp_path / "cv.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(DatasetLoadError):
        load_csv(path)


@pytest.mark.parametrize(
    "header",
    [
        ["candidate_id"],
        ["candidate_id", "resume_text", "resume_text"],
        ["candidate_id", "resume_text", ""],
    ],
)
def test_bad_schema_is_rejected(tmp_path: Path, header: list[str]) -> None:
    path = tmp_path / "cv.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerow(header)
    with pytest.raises(DatasetLoadError):
        load_csv(path)


def test_record_width_error_does_not_echo_sensitive_values(tmp_path: Path) -> None:
    path = tmp_path / "cv.csv"
    path.write_text("candidate_id,resume_text\n001,private@example.invalid,extra\n", "utf-8")
    with pytest.raises(DatasetLoadError) as raised:
        load_csv(path)
    assert "private@example.invalid" not in str(raised.value)


def test_header_only_file_is_a_valid_empty_table(tmp_path: Path) -> None:
    path = tmp_path / "cv.csv"
    path.write_text("candidate_id,resume_text\n", encoding="utf-8-sig")
    assert load_csv(path).rows == ()


def test_invalid_encoding_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "cv.csv"
    path.write_bytes(b"candidate_id,resume_text\n001,\xff\n")
    with pytest.raises(DatasetLoadError, match="UTF-8"):
        load_csv(path)


def test_raw_contents_are_unchanged(dataset_dir: Path) -> None:
    path = dataset_dir / "cv.csv"
    before = path.read_bytes()
    table = load_csv(path)
    assert path.read_bytes() == before
    assert "PRIVATE_SYNTHETIC_MARKER" not in repr(table)
