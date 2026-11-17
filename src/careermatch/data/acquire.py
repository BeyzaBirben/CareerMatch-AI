import argparse
import json
import os
import re
import tempfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from careermatch.data.audit import sha256_file
from careermatch.data.loader import FILES

REPOSITORY = "nonameee12233/job-resume-matching"
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class DatasetDownloadError(ValueError):
    pass


def approved_revision(review_path: Path) -> str:
    try:
        review = json.loads(review_path.read_text(encoding="utf-8"))
        approved = (
            isinstance(review, dict)
            and review.get("status") == "approved"
            and review.get("repository") == REPOSITORY
            and review.get("intended_use") == "local_educational_experimentation"
            and review.get("license_and_provenance_verified") is True
            and review.get("privacy_review_approved") is True
            and isinstance(review.get("evidence_urls"), list)
            and bool(review.get("evidence_urls"))
            and all(
                isinstance(url, str) and url.startswith("https://")
                for url in review["evidence_urls"]
            )
            and bool(review.get("reviewed_by", "").strip())
        )
        if not approved:
            raise DatasetDownloadError(
                "License/provenance/privacy review is unresolved. No download was started."
            )
        revision = review.get("source_revision", "")
        if not isinstance(revision, str) or re.fullmatch(r"[0-9a-f]{40}", revision) is None:
            raise DatasetDownloadError("Approved review must pin a full source commit SHA.")
        reviewed_on = date.fromisoformat(review["verified_on"])
        if reviewed_on > datetime.now(UTC).date():
            raise DatasetDownloadError("Review date cannot be in the future.")
        return revision
    except DatasetDownloadError:
        raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise DatasetDownloadError(
            "Review document is missing or invalid; no download started."
        ) from None


def download_dataset(
    review_path: Path,
    *,
    project_root: Path = PROJECT_ROOT,
    overwrite: bool = False,
    download_file: Callable[..., str] | None = None,
) -> dict[str, Any]:
    revision = approved_revision(Path(review_path))
    project_root = Path(project_root).resolve()
    raw = (project_root / "data" / "raw").resolve()
    if not raw.is_relative_to(project_root):
        raise DatasetDownloadError("Raw data directory resolves outside the project.")
    target = raw / "job_resume_matching"
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise DatasetDownloadError("Dataset destination must be a regular directory.")
    targets = [target / name for name in (*FILES, "download_manifest.json")]
    if not overwrite and any(path.exists() for path in targets):
        raise DatasetDownloadError("Dataset files already exist; use --overwrite explicitly.")
    if download_file is None:
        try:
            from huggingface_hub import hf_hub_download
        except ImportError:
            raise DatasetDownloadError(
                'Install the optional dependency: pip install -e ".[data]"'
            ) from None
        download_file = hf_hub_download
    raw.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".download-", dir=raw) as temporary:
        stage = Path(temporary)
        file_metadata = []
        for name in FILES:
            try:
                downloaded = Path(
                    download_file(
                        repo_id=REPOSITORY,
                        repo_type="dataset",
                        filename=name,
                        revision=revision,
                        local_dir=stage,
                        cache_dir=stage / ".hub-cache",
                    )
                )
                if not downloaded.resolve().is_relative_to(stage.resolve()):
                    raise DatasetDownloadError(
                        "Downloader returned a file outside staging storage."
                    )
                if not downloaded.is_file() or downloaded.stat().st_size == 0:
                    raise DatasetDownloadError(f"Downloaded {name} is missing or empty.")
                expected = stage / name
                if downloaded.resolve() != expected.resolve():
                    raise DatasetDownloadError("Downloader returned an unexpected file.")
                file_metadata.append(
                    {
                        "name": name,
                        "bytes": downloaded.stat().st_size,
                        "sha256": sha256_file(downloaded),
                    }
                )
            except DatasetDownloadError:
                raise
            except Exception:
                raise DatasetDownloadError(
                    f"Download failed for {name}; existing dataset files were not replaced."
                ) from None
        manifest = {
            "repository": REPOSITORY,
            "source_revision": revision,
            "downloaded_at": datetime.now(UTC).isoformat(),
            "intended_use": "local_educational_experimentation",
            "files": file_metadata,
        }
        (stage / "download_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        target.mkdir(parents=True, exist_ok=True)
        for name in (*FILES, "download_manifest.json"):
            destination = target / name
            if destination.is_symlink():
                raise DatasetDownloadError("Refusing to replace a symbolic link.")
        if not overwrite and any(path.exists() for path in targets):
            raise DatasetDownloadError("Destination changed during download; no files replaced.")
        for name in (*FILES, "download_manifest.json"):
            os.replace(stage / name, target / name)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download individually pinned CSVs after review.")
    parser.add_argument(
        "--review", type=Path, default=PROJECT_ROOT / "configs" / "dataset_access_review.json"
    )
    parser.add_argument("--overwrite", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        manifest = download_dataset(arguments.review, overwrite=arguments.overwrite)
    except (DatasetDownloadError, OSError) as error:
        message = (
            str(error)
            if isinstance(error, DatasetDownloadError)
            else "Local file operation failed."
        )
        parser.exit(2, message + "\n")
    print(
        f"Downloaded and verified {len(manifest['files'])} files at {manifest['source_revision']}."
    )
    return 0
