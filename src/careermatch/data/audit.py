import hashlib
import math
import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import combinations
from pathlib import Path
from typing import Any

from careermatch.data.embeddings import inspect_embeddings, parse_list
from careermatch.data.loader import FILES, CsvTable, DatasetTables, load_dataset
from careermatch.data.privacy import CATEGORIES, LABELS, distribution, pii_indicators

SCORE_COLUMNS = (
    "final_score",
    "raw_score",
    "semantic_score",
    "skill_score",
    "position_score",
    "category_score",
    "experience_score",
    "education_score",
    "candidate_rank_pct",
)
COLUMN_DESCRIPTIONS = {
    "candidate_id": "Candidate identifier (preserved as text)",
    "job_id": "Job identifier (preserved as text)",
    "source_row": "Original source row index",
    "target_position": "Target or inferred position",
    "resume_text": "Candidate text; never reproduced in reports",
    "clean_skills": "Textual skill representation",
    "clean_skills_json": "Serialized skill list",
    "education_text": "Education text; never reproduced in reports",
    "experience_text": "Experience text; never reproduced in reports",
    "years_experience": "Estimated experience years",
    "inferred_category": "Inferred candidate category",
    "embedding": "Precomputed vector; model identity unverified",
    "job_title": "Job title",
    "category": "Job category",
    "job_description": "Original job description",
    "job_text": "Processed job description",
    "years_required": "Estimated required experience years",
    "label_strength": "Provided compatibility label",
    "candidate_rank": "Provided within-candidate job rank",
    **{
        name: "Provided score or rank percentile; not an independent outcome"
        for name in SCORE_COLUMNS
    },
}


def number(value: str) -> float | None:
    try:
        parsed = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def summarize(values: Iterable[float]) -> dict[str, int | float | None]:
    ordered = sorted(values)
    if not ordered:
        return dict.fromkeys(("min", "max", "mean", "p25", "median", "p75", "p95")) | {"count": 0}

    def percentile(fraction: float) -> float:
        index = (len(ordered) - 1) * fraction
        left = int(index)
        right = min(left + 1, len(ordered) - 1)
        weight = index - left
        return (1 - weight) * ordered[left] + weight * ordered[right]

    return {
        "count": len(ordered),
        "min": ordered[0],
        "max": ordered[-1],
        "mean": statistics.mean(ordered),
        "p25": percentile(0.25),
        "median": percentile(0.5),
        "p75": percentile(0.75),
        "p95": percentile(0.95),
    }


def numeric_summary(
    rows: tuple[dict[str, str], ...],
    column: str,
    bounds: tuple[float | None, float | None] = (None, None),
    *,
    integer: bool = False,
) -> dict[str, Any]:
    counts = {
        "missing": 0,
        "invalid_numeric": 0,
        "non_finite": 0,
        "out_of_bounds": 0,
        "non_integer": 0,
    }
    values = []
    for row in rows:
        value = row[column]
        if not value.strip():
            counts["missing"] += 1
            continue
        try:
            parsed = float(value)
        except (ValueError, OverflowError):
            counts["invalid_numeric"] += 1
            continue
        if not math.isfinite(parsed):
            counts["non_finite"] += 1
            continue
        values.append(parsed)
        if (bounds[0] is not None and parsed < bounds[0]) or (
            bounds[1] is not None and parsed > bounds[1]
        ):
            counts["out_of_bounds"] += 1
        if integer and not parsed.is_integer():
            counts["non_integer"] += 1
    return {"statistics": summarize(values), **counts, "expected_range": list(bounds)}


def duplicate_stats(values: Iterable[str | tuple[str, ...]]) -> dict[str, int]:
    counts = Counter(values)
    return {
        "duplicate_groups": sum(count > 1 for count in counts.values()),
        "extra_duplicate_rows": sum(count - 1 for count in counts.values()),
    }


def schema_summary(table: CsvTable) -> list[dict[str, Any]]:
    result = []
    for index, column in enumerate(table.columns):
        name = column if column in COLUMN_DESCRIPTIONS else f"unrecognized_column_{index + 1}"
        excluded = column in table.excluded_columns
        values = [] if excluded else [row[column] for row in table.rows]
        nonempty = [value for value in values if value.strip()]
        if column in ("candidate_id", "job_id"):
            dtype = "identifier_string"
        elif excluded:
            dtype = "not_loaded"
        elif not nonempty:
            dtype = "empty"
        else:
            numeric = sum(number(value) is not None for value in nonempty)
            dtype = "numeric_text" if numeric == len(nonempty) else "text_or_mixed"
        result.append(
            {
                "name": name,
                "description": COLUMN_DESCRIPTIONS.get(column, "Unrecognized column name redacted"),
                "inferred_type": dtype,
                "missing_blank_values": None if excluded else len(values) - len(nonempty),
            }
        )
    return result


def skills_summary(table: CsvTable) -> dict[str, Any]:
    column = next(
        (name for name in ("clean_skills_json", "clean_skills") if name in table.columns), None
    )
    if column is None:
        return {"available": False}
    counts = {
        "missing": 0,
        "malformed_or_non_list": 0,
        "invalid_items": 0,
        "valid_lists": 0,
        "empty_lists": 0,
    }
    lengths = []
    for row in table.rows:
        value = row[column]
        if not value.strip():
            counts["missing"] += 1
            continue
        parsed, _ = parse_list(value)
        if parsed is None:
            counts["malformed_or_non_list"] += 1
        elif any(not isinstance(item, str) or not item.strip() for item in parsed):
            counts["invalid_items"] += 1
        else:
            counts["valid_lists"] += 1
            counts["empty_lists"] += not parsed
            lengths.append(float(len(parsed)))
    return {"available": True, "column": column, **counts, "list_lengths": summarize(lengths)}


def normalized_text(value: str) -> str:
    return " ".join(value.casefold().split())


def near_duplicates(
    descriptions: Iterable[str], *, threshold: float = 0.9, max_comparisons: int = 10_000
) -> dict[str, Any]:
    unique = sorted({normalized_text(value) for value in descriptions if value.strip()})
    token_sets = [set(re.findall(r"\w+", value)) for value in unique]
    token_sets = [tokens for tokens in token_sets if tokens]
    comparisons = 0
    found = 0
    truncated = False
    for left, right in combinations(token_sets, 2):
        if min(len(left), len(right)) / max(len(left), len(right)) < threshold:
            continue
        if comparisons == max_comparisons:
            truncated = True
            break
        comparisons += 1
        found += len(left & right) / len(left | right) >= threshold
    return {
        "method": "word_set_jaccard",
        "threshold": threshold,
        "unique_nonempty_descriptions": len(token_sets),
        "eligible_pairs_compared": comparisons,
        "max_comparisons": max_comparisons,
        "near_duplicate_pairs": found,
        "truncated": truncated,
        "limitation": "normalized_exact_duplicates_excluded; word_order_ignored",
    }


def profile_summary(table: CsvTable, *, candidate: bool) -> dict[str, Any]:
    identity = "candidate_id" if candidate else "job_id"
    text_column = "resume_text" if candidate else "job_description"
    category = "inferred_category" if candidate else "category"
    experience = "years_experience" if candidate else "years_required"
    identities = [row[identity] for row in table.rows if row[identity].strip()]
    texts = [row[text_column] for row in table.rows]
    result: dict[str, Any] = {
        "records": len(table.rows),
        "columns": schema_summary(table),
        "unique_ids": len(set(identities)),
        "missing_ids": len(table.rows) - len(identities),
        "ids_with_outer_whitespace": sum(value != value.strip() for value in identities),
        "duplicate_ids": duplicate_stats(identities),
        "empty_texts": sum(not text.strip() for text in texts),
        "text_lengths": summarize(float(len(text)) for text in texts),
        "duplicate_normalized_texts": duplicate_stats(
            normalized_text(text) for text in texts if text.strip()
        ),
        "category_distribution": distribution((row[category] for row in table.rows), CATEGORIES)
        if category in table.columns
        else None,
        "skills": skills_summary(table),
        "experience": numeric_summary(table.rows, experience, (0, 80))
        if experience in table.columns
        else None,
        "experience_bound_note": "values_above_80_flagged_for_review_not_automatically_corrected",
        "pii_indicators": pii_indicators(table.rows),
    }
    if not candidate:
        result["near_duplicate_descriptions"] = near_duplicates(texts)
        result["empty_titles"] = (
            sum(not row["job_title"].strip() for row in table.rows)
            if "job_title" in table.columns
            else None
        )
    return result


def score_relationships(
    rows: tuple[dict[str, str], ...], columns: tuple[str, ...]
) -> dict[str, Any]:
    by_label: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        label = row["label_strength"].strip()
        safe_label = label if label in LABELS else "OTHER_REDACTED"
        final = number(row["final_score"])
        if final is not None:
            by_label[safe_label].append(final)
    correlations = {}
    for column in SCORE_COLUMNS:
        if column == "final_score" or column not in columns:
            continue
        pairs = [(number(row["final_score"]), number(row[column])) for row in rows]
        valid = [(left, right) for left, right in pairs if left is not None and right is not None]
        coefficient = None
        if len(valid) >= 2:
            try:
                coefficient = statistics.correlation(
                    [pair[0] for pair in valid], [pair[1] for pair in valid]
                )
                coefficient = coefficient if math.isfinite(coefficient) else None
            except (statistics.StatisticsError, OverflowError, ValueError):
                coefficient = None
        correlations[column] = {"paired_records": len(valid), "pearson": coefficient}
    return {
        "final_score_by_label": {
            key: summarize(values) for key, values in sorted(by_label.items())
        },
        "component_correlations": correlations,
        "formula_verified": False,
        "label_generation_verified": False,
        "interpretation": "correlation_does_not_establish_the_score_formula_or_independent_labels",
    }


def matches_summary(tables: DatasetTables) -> dict[str, Any]:
    table = tables.matches
    candidate_ids = {
        row["candidate_id"] for row in tables.candidates.rows if row["candidate_id"].strip()
    }
    job_ids = {row["job_id"] for row in tables.jobs.rows if row["job_id"].strip()}
    candidate_counts = Counter(
        row["candidate_id"] for row in table.rows if row["candidate_id"].strip()
    )
    job_counts = Counter(row["job_id"] for row in table.rows if row["job_id"].strip())
    pairs = [
        (row["candidate_id"], row["job_id"])
        for row in table.rows
        if row["candidate_id"].strip() and row["job_id"].strip()
    ]
    labels = distribution((row["label_strength"] for row in table.rows), LABELS)
    ranks: list[tuple[str, str]] = []
    ranked: dict[str, list[tuple[float, float]]] = defaultdict(list)
    pair_scores: dict[tuple[str, str], set[float]] = defaultdict(set)
    for row in table.rows:
        final = number(row["final_score"])
        if final is not None:
            pair_scores[(row["candidate_id"], row["job_id"])].add(final)
        rank = number(row.get("candidate_rank", ""))
        if row["candidate_id"].strip() and rank is not None and rank >= 1 and rank.is_integer():
            ranks.append((row["candidate_id"], str(int(rank))))
            if final is not None:
                ranked[row["candidate_id"]].append((rank, final))
    adjacent_inversions = 0
    for values in ranked.values():
        ordered = sorted(values)
        adjacent_inversions += sum(
            next_rank > rank and next_score > score
            for (rank, score), (next_rank, next_score) in zip(ordered, ordered[1:], strict=False)
        )
    positives = {"weak_positive", "medium_positive", "strong_positive"}
    return {
        "records": len(table.rows),
        "columns": schema_summary(table),
        "distinct_candidates": len(candidate_counts),
        "distinct_jobs": len(job_counts),
        "duplicate_pairs": duplicate_stats(pairs),
        "pairs_with_conflicting_final_scores": sum(
            len(scores) > 1 for scores in pair_scores.values()
        ),
        "missing_candidate_ids": sum(not row["candidate_id"].strip() for row in table.rows),
        "missing_job_ids": sum(not row["job_id"].strip() for row in table.rows),
        "dangling_candidate_reference_rows": sum(
            bool(row["candidate_id"].strip()) and row["candidate_id"] not in candidate_ids
            for row in table.rows
        ),
        "dangling_job_reference_rows": sum(
            bool(row["job_id"].strip()) and row["job_id"] not in job_ids for row in table.rows
        ),
        "unreferenced_candidate_ids": len(candidate_ids - candidate_counts.keys()),
        "unreferenced_job_ids": len(job_ids - job_counts.keys()),
        "pairs_per_candidate": summarize(float(value) for value in candidate_counts.values()),
        "pairs_per_job": summarize(float(value) for value in job_counts.values()),
        "candidates_in_multiple_rows": sum(value > 1 for value in candidate_counts.values()),
        "jobs_in_multiple_rows": sum(value > 1 for value in job_counts.values()),
        "label_distribution": labels,
        "only_known_positive_labels_observed": bool(table.rows) and set(labels) <= positives,
        "known_negative_labels_observed": any("negative" in label for label in labels),
        "majority_label_fraction": max(labels.values()) / len(table.rows) if table.rows else None,
        "minority_label_fraction": min(labels.values()) / len(table.rows) if table.rows else None,
        "max_min_label_count_ratio": max(labels.values()) / min(labels.values())
        if labels
        else None,
        "scores": {
            column: numeric_summary(
                table.rows,
                column,
                (None, None)
                if column == "raw_score"
                else (-1, 1)
                if column == "semantic_score"
                else (0, 1),
            )
            for column in SCORE_COLUMNS
            if column in table.columns
        },
        "rank": numeric_summary(table.rows, "candidate_rank", (1, None), integer=True)
        if "candidate_rank" in table.columns
        else None,
        "duplicate_candidate_ranks": duplicate_stats(ranks),
        "adjacent_rank_score_inversions": adjacent_inversions,
        "score_relationships": score_relationships(table.rows, table.columns),
    }


def sha256_file(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def audit_dataset(
    directory: Path,
    *,
    sample_size: int = 20,
    expected_dimension: int = 768,
    source_kind: str = "authorized-local",
    revision: str | None = None,
) -> dict[str, Any]:
    if source_kind not in ("synthetic", "authorized-local"):
        raise ValueError("Source kind must be synthetic or authorized-local.")
    if revision is not None and re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("Revision must be a full lowercase commit SHA.")
    if sample_size < 0 or expected_dimension < 1:
        raise ValueError("Invalid embedding sample options.")
    directory = Path(directory)
    tables = load_dataset(directory)
    return {
        "schema_version": 1,
        "source_kind": source_kind,
        "source_revision": revision or "unverified",
        "files": [
            {
                "name": name,
                "bytes": (directory / name).stat().st_size,
                "sha256": sha256_file(directory / name),
            }
            for name in FILES
        ],
        "candidates": profile_summary(tables.candidates, candidate=True),
        "jobs": profile_summary(tables.jobs, candidate=False),
        "matches": matches_summary(tables),
        "embeddings": {
            name: inspect_embeddings(
                directory / name, sample_size=sample_size, expected_dimension=expected_dimension
            )
            for name in ("cv.csv", "job.csv")
        },
        "limitations": [
            "Missing means blank or whitespace; textual null markers are not silently coerced.",
            "Embedding strings are read by the CSV parser but excluded from retained basic tables.",
            "Embedding validity describes only the first N sampled rows, never the entire column.",
            "PII heuristics miss names/addresses and do not verify anonymity.",
            "Unknown categories, labels and column names are redacted from reports.",
            "No record text, identifiers, skill values or row examples are exported.",
            "No training split or ranking model is created.",
        ],
    }
