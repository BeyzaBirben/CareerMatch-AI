import json
from pathlib import Path
from typing import Any

import pytest

from careermatch.data.acquire import (
    REPOSITORY,
    DatasetDownloadError,
    approved_revision,
    download_dataset,
)
from careermatch.data.loader import FILES

pytestmark = pytest.mark.usefixtures("offline_network")
REVISION = "a" * 40


@pytest.fixture
def approved_review(tmp_path: Path) -> Path:
    path = tmp_path / "review.json"
    path.write_text(
        json.dumps(
            {
                "status": "approved",
                "repository": REPOSITORY,
                "source_revision": REVISION,
                "verified_on": "2026-01-01",
                "reviewed_by": "synthetic test reviewer",
                "intended_use": "local_educational_experimentation",
                "license_and_provenance_verified": True,
                "privacy_review_approved": True,
                "evidence_urls": ["https://evidence.invalid/synthetic-fixture"],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_unresolved_review_prevents_any_download(tmp_path: Path) -> None:
    path = tmp_path / "review.json"
    path.write_text('{"status": "unresolved"}', encoding="utf-8")

    def forbidden(**kwargs: Any) -> str:
        raise AssertionError("Downloader must not run.")

    with pytest.raises(DatasetDownloadError, match="unresolved"):
        download_dataset(path, project_root=tmp_path, download_file=forbidden)
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize(
    "replacement",
    [
        {"source_revision": "main"},
        {"license_and_provenance_verified": False},
        {"privacy_review_approved": False},
        {"verified_on": "2999-01-01"},
        {"reviewed_by": ""},
        {"evidence_urls": []},
        {"repository": "unreviewed/repository"},
    ],
)
def test_review_requirements_cannot_be_omitted(
    approved_review: Path,
    replacement: dict[str, Any],
) -> None:
    review = json.loads(approved_review.read_text("utf-8"))
    review.update(replacement)
    approved_review.write_text(json.dumps(review), encoding="utf-8")
    with pytest.raises(DatasetDownloadError):
        approved_revision(approved_review)


def test_downloads_three_files_at_one_revision(
    tmp_path: Path,
    approved_review: Path,
) -> None:
    calls = []

    def fake_download(**kwargs: Any) -> str:
        calls.append(kwargs)
        path = Path(kwargs["local_dir"]) / kwargs["filename"]
        path.write_bytes(b"synthetic-only\n")
        return str(path)

    result = download_dataset(approved_review, project_root=tmp_path, download_file=fake_download)
    target = tmp_path / "data/raw/job_resume_matching"
    assert [call["filename"] for call in calls] == list(FILES)
    assert all(call["revision"] == REVISION and call["repo_type"] == "dataset" for call in calls)
    assert result["source_revision"] == REVISION
    assert all(item["bytes"] > 0 and len(item["sha256"]) == 64 for item in result["files"])
    assert json.loads((target / "download_manifest.json").read_text("utf-8")) == result
    assert not list((tmp_path / "data/raw").glob(".download-*"))


def test_existing_files_require_explicit_overwrite(
    tmp_path: Path,
    approved_review: Path,
) -> None:
    target = tmp_path / "data/raw/job_resume_matching"
    target.mkdir(parents=True)
    (target / "cv.csv").write_bytes(b"old")

    def fake_download(**kwargs: Any) -> str:
        path = Path(kwargs["local_dir"]) / kwargs["filename"]
        path.write_bytes(b"replacement")
        return str(path)

    with pytest.raises(DatasetDownloadError, match="overwrite"):
        download_dataset(approved_review, project_root=tmp_path, download_file=fake_download)
    assert (target / "cv.csv").read_bytes() == b"old"
    download_dataset(
        approved_review,
        project_root=tmp_path,
        overwrite=True,
        download_file=fake_download,
    )
    assert (target / "cv.csv").read_bytes() == b"replacement"


def test_network_failure_preserves_existing_data_and_redacts_errors(
    tmp_path: Path,
    approved_review: Path,
) -> None:
    target = tmp_path / "data/raw/job_resume_matching"
    target.mkdir(parents=True)
    (target / "cv.csv").write_bytes(b"old")

    def failing_download(**kwargs: Any) -> str:
        if kwargs["filename"] == "job.csv":
            raise ConnectionError("private@example.invalid secret-token")
        path = Path(kwargs["local_dir"]) / kwargs["filename"]
        path.write_bytes(b"new")
        return str(path)

    with pytest.raises(DatasetDownloadError, match="Download failed") as raised:
        download_dataset(
            approved_review,
            project_root=tmp_path,
            overwrite=True,
            download_file=failing_download,
        )
    assert "private@example.invalid" not in str(raised.value)
    assert "secret-token" not in str(raised.value)
    assert (target / "cv.csv").read_bytes() == b"old"
    assert not (target / "download_manifest.json").exists()


@pytest.mark.parametrize("create_empty", [True, False])
def test_empty_or_missing_download_is_rejected(
    tmp_path: Path,
    approved_review: Path,
    create_empty: bool,
) -> None:
    def fake_download(**kwargs: Any) -> str:
        path = Path(kwargs["local_dir"]) / kwargs["filename"]
        if create_empty:
            path.write_bytes(b"")
        return str(path)

    with pytest.raises(DatasetDownloadError, match="missing or empty"):
        download_dataset(approved_review, project_root=tmp_path, download_file=fake_download)
    assert not (tmp_path / "data/raw/job_resume_matching/download_manifest.json").exists()


def test_invalid_review_content_is_reported_safely(tmp_path: Path) -> None:
    path = tmp_path / "review.json"
    path.write_text("not-json private@example.invalid", encoding="utf-8")
    with pytest.raises(DatasetDownloadError, match="invalid") as raised:
        approved_revision(path)
    assert "private@example.invalid" not in str(raised.value)
