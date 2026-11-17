import ast
import json
import math
from collections import Counter
from itertools import islice
from pathlib import Path
from typing import Any

from careermatch.data.loader import csv_reader, iter_records

MAX_LITERAL_LENGTH = 100_000


def parse_list(value: str) -> tuple[list[Any] | None, str]:
    if len(value) > MAX_LITERAL_LENGTH:
        return None, "too_large"
    try:
        parsed = json.loads(value)
        representation = "json"
    except (ValueError, RecursionError):
        try:
            parsed = ast.literal_eval(value)
            representation = "python_literal"
        except (ValueError, SyntaxError, TypeError, RecursionError, MemoryError):
            return None, "malformed"
    return (parsed, representation) if isinstance(parsed, list) else (None, "not_a_list")


def inspect_vector(value: str, expected_dimension: int = 768) -> dict[str, Any]:
    if expected_dimension < 1:
        raise ValueError("Expected dimension must be positive.")
    if not value.strip():
        return {"status": "missing", "dimension": None, "representation": None}
    vector, representation = parse_list(value)
    if vector is None:
        return {"status": representation, "dimension": None, "representation": None}
    status = "valid"
    if any(type(number) not in (int, float) for number in vector):
        status = "non_numeric"
    else:
        try:
            if any(not math.isfinite(number) for number in vector):
                status = "non_finite"
        except OverflowError:
            status = "non_finite"
    if status == "valid" and len(vector) != expected_dimension:
        status = "dimension_mismatch"
    return {"status": status, "dimension": len(vector), "representation": representation}


def inspect_embeddings(
    path: Path, *, sample_size: int = 20, expected_dimension: int = 768
) -> dict[str, Any]:
    if sample_size < 0 or expected_dimension < 1:
        raise ValueError("Sample size must be nonnegative and dimension must be positive.")
    with csv_reader(path) as (columns, _):
        available = "embedding" in columns
    result: dict[str, Any] = {
        "available": available,
        "sample_strategy": "first_n_rows",
        "sample_limit": sample_size,
        "expected_dimension": expected_dimension,
        "sampled_rows": 0,
        "statuses": {},
        "dimensions": {},
        "representations": {},
        "model_identity": "unverified",
        "full_column_validated": False,
    }
    if not available:
        return result
    statuses: Counter[str] = Counter()
    dimensions: Counter[str] = Counter()
    representations: Counter[str] = Counter()
    records = iter_records(path)
    try:
        for record in islice(records, sample_size):
            inspection = inspect_vector(record["embedding"], expected_dimension)
            result["sampled_rows"] += 1
            statuses[inspection["status"]] += 1
            if inspection["dimension"] is not None:
                dimensions[str(inspection["dimension"])] += 1
            if inspection["representation"] is not None:
                representations[inspection["representation"]] += 1
    finally:
        records.close()
    result["statuses"] = dict(sorted(statuses.items()))
    result["dimensions"] = dict(sorted(dimensions.items()))
    result["representations"] = dict(sorted(representations.items()))
    return result
