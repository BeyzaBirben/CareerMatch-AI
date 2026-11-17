import csv
import json
import shutil
from pathlib import Path

import pytest

from careermatch.data import cli
from careermatch.data.audit import audit_dataset
from careermatch.data.loader import FILES
from careermatch.data.reporting import render_markdown, write_reports

pytestmark = pytest.mark.usefixtures("offline_network")


def test_audit_report_pipeline_is_reproducible_and_privacy_safe(
    dataset_dir: Path,
    tmp_path: Path,
) -> None:
    before = {name: (dataset_dir / name).read_bytes() for name in FILES}
    result = audit_dataset(dataset_dir, source_kind="synthetic", expected_dimension=3)
    paths = write_reports(result, tmp_path / "reports")
    output = "\n".join(path.read_text("utf-8") for path in paths)
    assert "SYNTHETIC FIXTURE ONLY" in output
    for value in (
        "PRIVATE_SYNTHETIC",
        "fixture@example.invalid",
        "candidate_001",
        "private-label@example.invalid",
    ):
        assert value not in output
    assert json.loads(paths[0].read_text("utf-8")) == result
    assert audit_dataset(dataset_dir, source_kind="synthetic", expected_dimension=3) == result
    assert before == {name: (dataset_dir / name).read_bytes() for name in FILES}
    with pytest.raises(ValueError, match="overwrite"):
        write_reports(result, tmp_path / "reports")
    write_reports(result, tmp_path / "reports", overwrite=True)


def test_unrecognized_headers_are_redacted(dataset_dir: Path) -> None:
    path = dataset_dir / "cv.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    rows[0].append("private-header@example.invalid")
    for row in rows[1:]:
        row.append("PRIVATE_EXTRA_COLUMN_VALUE")
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)
    result = audit_dataset(dataset_dir, source_kind="synthetic")
    serialized = json.dumps(result) + render_markdown(result)
    assert "private-header@example.invalid" not in serialized
    assert "PRIVATE_EXTRA_COLUMN_VALUE" not in serialized
    assert "unrecognized_column_" in serialized


def test_cli_generates_ignored_synthetic_reports(
    tmp_path: Path,
    dataset_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    destination = tmp_path / "data/raw/synthetic"
    destination.parent.mkdir(parents=True)
    shutil.copytree(dataset_dir, destination)
    output = tmp_path / "data/processed/audit"
    assert (
        cli.main(
            [
                "--input-dir",
                str(destination),
                "--output-dir",
                str(output),
                "--source-kind",
                "synthetic",
                "--expected-embedding-dimension",
                "3",
            ]
        )
        == 0
    )
    assert (output / "audit.json").is_file()
    assert "PRIVATE_SYNTHETIC" not in capsys.readouterr().out


def test_cli_refuses_public_output_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    with pytest.raises(SystemExit) as raised:
        cli.main(
            [
                "--source-kind",
                "synthetic",
                "--input-dir",
                str(tmp_path / "data/raw"),
                "--output-dir",
                str(tmp_path / "docs"),
            ]
        )
    assert raised.value.code == 2


def test_real_data_audit_requires_resolved_review(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    review = tmp_path / "review.json"
    review.write_text('{"status": "unresolved"}', encoding="utf-8")
    with pytest.raises(SystemExit) as raised:
        cli.main(
            [
                "--input-dir",
                str(tmp_path / "data/raw/job_resume_matching"),
                "--output-dir",
                str(tmp_path / "data/processed/audit"),
                "--review",
                str(review),
            ]
        )
    assert raised.value.code == 2


def test_real_data_cli_checks_manifest_before_reading_records(
    tmp_path: Path,
    dataset_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from careermatch.data.acquire import REPOSITORY

    monkeypatch.setattr(cli, "PROJECT_ROOT", tmp_path)
    destination = tmp_path / "data/raw/job_resume_matching"
    destination.parent.mkdir(parents=True)
    shutil.copytree(dataset_dir, destination)
    review = tmp_path / "review.json"
    revision = "b" * 40
    review.write_text(
        json.dumps(
            {
                "status": "approved",
                "repository": REPOSITORY,
                "source_revision": revision,
                "verified_on": "2026-01-01",
                "reviewed_by": "synthetic test reviewer",
                "intended_use": "local_educational_experimentation",
                "license_and_provenance_verified": True,
                "privacy_review_approved": True,
                "evidence_urls": ["https://evidence.invalid/synthetic-only"],
            }
        ),
        encoding="utf-8",
    )
    result = audit_dataset(destination, source_kind="synthetic")
    manifest = {"source_revision": revision, "files": result["files"]}
    (destination / "download_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    arguments = [
        "--input-dir",
        str(destination),
        "--output-dir",
        str(tmp_path / "data/processed/audit"),
        "--review",
        str(review),
    ]
    assert cli.main(arguments) == 0
    (destination / "cv.csv").write_text("private@example.invalid", encoding="utf-8")
    with pytest.raises(SystemExit) as raised:
        cli.main([*arguments, "--overwrite"])
    assert raised.value.code == 2
