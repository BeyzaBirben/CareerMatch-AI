import argparse
import json
from pathlib import Path

from careermatch.data.acquire import PROJECT_ROOT, DatasetDownloadError, approved_revision
from careermatch.data.audit import audit_dataset, sha256_file
from careermatch.data.loader import DatasetLoadError
from careermatch.data.reporting import write_reports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate aggregate dataset quality reports.")
    parser.add_argument(
        "--input-dir", type=Path, default=PROJECT_ROOT / "data/raw/job_resume_matching"
    )
    parser.add_argument(
        "--output-dir", type=Path, default=PROJECT_ROOT / "data/processed/dataset_audit"
    )
    parser.add_argument(
        "--source-kind", choices=("synthetic", "authorized-local"), default="authorized-local"
    )
    parser.add_argument(
        "--review", type=Path, default=PROJECT_ROOT / "configs/dataset_access_review.json"
    )
    parser.add_argument("--embedding-sample-size", type=int, default=20)
    parser.add_argument("--expected-embedding-dimension", type=int, default=768)
    parser.add_argument("--overwrite", action="store_true")
    arguments = parser.parse_args(argv)
    try:
        raw_root = (PROJECT_ROOT / "data/raw").resolve()
        input_directory = arguments.input_dir.resolve()
        output_directory = arguments.output_dir.resolve()
        if not input_directory.is_relative_to(raw_root):
            raise ValueError("Input must remain inside Git-ignored data/raw storage.")
        if not output_directory.is_relative_to((PROJECT_ROOT / "data/processed").resolve()):
            raise ValueError("Output must remain inside Git-ignored data/processed storage.")
        if input_directory == output_directory or output_directory.is_relative_to(input_directory):
            raise ValueError("Reports cannot be written into raw input storage.")
        revision = None
        if arguments.source_kind == "authorized-local":
            revision = approved_revision(arguments.review)
            manifest = json.loads((input_directory / "download_manifest.json").read_text("utf-8"))
            if not isinstance(manifest, dict) or manifest.get("source_revision") != revision:
                raise ValueError("Local dataset revision does not match the approved review.")
            observed = [
                {
                    "name": name,
                    "bytes": (input_directory / name).stat().st_size,
                    "sha256": sha256_file(input_directory / name),
                }
                for name in ("cv.csv", "job.csv", "matches.csv")
            ]
            if observed != manifest.get("files"):
                raise ValueError("Local file checksums do not match the download manifest.")
        result = audit_dataset(
            input_directory,
            sample_size=arguments.embedding_sample_size,
            expected_dimension=arguments.expected_embedding_dimension,
            source_kind=arguments.source_kind,
            revision=revision,
        )
        if arguments.source_kind == "authorized-local":
            if result["files"] != manifest.get("files"):
                raise ValueError("Local file checksums do not match the download manifest.")
        write_reports(result, output_directory, overwrite=arguments.overwrite)
    except (ValueError, OSError) as error:
        if isinstance(error, (DatasetLoadError, DatasetDownloadError)) or type(error) is ValueError:
            message = str(error)
        else:
            message = "Local data or report files could not be accessed."
        parser.exit(2, message + "\n")
    print("Aggregate audit reports created. No record-level data was printed.")
    return 0
