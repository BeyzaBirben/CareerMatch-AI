import json
from pathlib import Path
from typing import Any


def render_markdown(result: dict[str, Any]) -> str:
    kind = result["source_kind"]
    heading = (
        "SYNTHETIC FIXTURE ONLY" if kind == "synthetic" else "LOCAL DATA; NOT LICENSE APPROVAL"
    )
    sections = [
        "# Dataset audit",
        heading,
        "This report contains aggregate checks only. It does not authorize "
        "source data use or redistribution.",
        f"Source revision: {result['source_revision']}",
    ]
    for title, key in (
        ("File provenance", "files"),
        ("Candidate data", "candidates"),
        ("Job data", "jobs"),
        ("Match data", "matches"),
        ("Embedding sample", "embeddings"),
        ("Limitations", "limitations"),
    ):
        sections.extend(
            [
                "## " + title,
                "```json\n"
                + json.dumps(
                    result[key], ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False
                )
                + "\n```",
            ]
        )
    sections.extend(
        [
            "## Interpretation and split design",
            "Unobserved pairs are unlabeled, never automatic negatives. "
            "Correlations and label-score ranges do not prove the generation formula. "
            "Existing scores, ranks and components are not independent features "
            "for predicting those same targets.",
            "Split candidate IDs before fitting, with duplicate resume groups together. "
            "For unseen-job evaluation, group jobs and duplicate descriptions. "
            "For both-new evaluation, hold out both entity sets and report "
            "discarded cross-group pairs. Fit transformations on training data only.",
            "Choose weights on validation data only. Use independently judged relevance. "
            "Positive-only labels cannot establish binary false-positive performance. "
            "A time split requires verified timestamps. This audit writes no splits.",
        ]
    )
    return "\n\n".join(sections) + "\n"


def write_reports(
    result: dict[str, Any], directory: Path, *, overwrite: bool = False
) -> tuple[Path, Path]:
    directory = Path(directory)
    targets = (directory / "audit.json", directory / "audit.md")
    if not overwrite and any(path.exists() for path in targets):
        raise ValueError("Audit reports already exist; use --overwrite explicitly.")
    markdown = render_markdown(result)
    serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    directory.mkdir(parents=True, exist_ok=True)
    targets[0].write_text(serialized + "\n", encoding="utf-8", newline="\n")
    targets[1].write_text(markdown, encoding="utf-8", newline="\n")
    return targets
