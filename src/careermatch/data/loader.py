import csv
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

FILES = ("cv.csv", "job.csv", "matches.csv")
REQUIRED_COLUMNS = {
    "cv.csv": frozenset({"candidate_id", "resume_text"}),
    "job.csv": frozenset({"job_id", "job_description"}),
    "matches.csv": frozenset({"candidate_id", "job_id", "label_strength", "final_score"}),
}
MAX_FIELD_SIZE = 8 * 1024 * 1024


class DatasetLoadError(ValueError):
    pass


@dataclass(frozen=True)
class CsvTable:
    name: str
    columns: tuple[str, ...]
    rows: tuple[dict[str, str], ...] = field(repr=False)
    excluded_columns: tuple[str, ...] = ()


@dataclass(frozen=True)
class DatasetTables:
    candidates: CsvTable
    jobs: CsvTable
    matches: CsvTable


@contextmanager
def csv_reader(path: Path) -> Iterator[tuple[tuple[str, ...], Iterator[list[str]]]]:
    handle: TextIO | None = None
    previous_limit = csv.field_size_limit()
    try:
        csv.field_size_limit(MAX_FIELD_SIZE)
        handle = path.open("r", encoding="utf-8-sig", newline="")
        reader = csv.reader(handle, strict=True)
        header = next(reader, None)
        if not header or not any(header):
            raise DatasetLoadError("CSV is empty or has no header.")
        if any(not name.strip() for name in header) or len(header) != len(set(header)):
            raise DatasetLoadError("CSV contains empty or duplicate column names.")
        yield tuple(header), reader
    except FileNotFoundError:
        raise DatasetLoadError("A required CSV file is missing.") from None
    except (OSError, UnicodeError, csv.Error):
        raise DatasetLoadError("CSV could not be read as well-formed UTF-8 data.") from None
    finally:
        if handle is not None:
            handle.close()
        csv.field_size_limit(previous_limit)


def iter_records(path: Path) -> Iterator[dict[str, str]]:
    with csv_reader(path) as (columns, rows):
        for line, values in enumerate(rows, start=2):
            if not values:
                continue
            if len(values) != len(columns):
                raise DatasetLoadError(f"CSV record {line} has an unexpected field count.")
            yield dict(zip(columns, values, strict=True))


def load_csv(path: Path, *, include_embeddings: bool = False) -> CsvTable:
    path = Path(path)
    if path.name not in REQUIRED_COLUMNS:
        raise DatasetLoadError("Expected cv.csv, job.csv or matches.csv.")
    with csv_reader(path) as (columns, rows):
        missing = REQUIRED_COLUMNS[path.name] - set(columns)
        if missing:
            raise DatasetLoadError("Missing required columns: " + ", ".join(sorted(missing)))
        excluded = ("embedding",) if "embedding" in columns and not include_embeddings else ()
        records = []
        for line, values in enumerate(rows, start=2):
            if not values:
                continue
            if len(values) != len(columns):
                raise DatasetLoadError(f"CSV record {line} has an unexpected field count.")
            records.append(
                {
                    key: value
                    for key, value in zip(columns, values, strict=True)
                    if key not in excluded
                }
            )
    return CsvTable(path.name, columns, tuple(records), excluded)


def load_dataset(directory: Path) -> DatasetTables:
    return DatasetTables(*(load_csv(Path(directory) / name) for name in FILES))
