import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from careermatch.evaluation.annotations import validate_annotations
from careermatch.evaluation.freeze import FROZEN, REFERENCE_DIGEST, REVISION, verify_revision
from careermatch.evaluation.protocol import check_holdout_sources, digest, validate_dataset
from careermatch.evaluation.reference import ROOT, job, parse_json, profile
from careermatch.evaluation.study import verify_archive
from careermatch.matching.hybrid.enhanced import catalogs

from .measures import HYBRIDS, OVERLAP, VARIANTS, label_statistics

PRIVATE = Path(r"C:\Users\Beyza\OneDrive\Belgeler\CareerMatchPrivate")
PACKAGE = PRIVATE / "exploratory-frozen-v1"
OUTPUT = PRIVATE / "exploratory-results-v1"
MANIFEST = "b003331ac51afd41bd36eda19545e0bbbeaca98a55f4bff29fd9c461971a6b19"
REVISED = "cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38"
FILES = {
    *[v + "/" + n + ".json" for v in VARIANTS for n in ("ranking", "annotations")],
    "review_provenance.json",
    "evaluation_plan.json",
    "DATASET_FREEZE_REPORT.md",
}


ARCHIVE = ROOT / "artifacts/model-evaluation/original-1.1.0-source.zip"
ARCHIVE_SHA = "06b88be90c3cb1e499614d9ff11fc16b10b0f1f26c3e14d108e6a8d95a79f594"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()


def checked_path(path):
    path = Path(path).absolute()
    require(
        ".." not in path.parts
        and path.resolve() == path
        and not any(p.is_symlink() for p in (path, *path.parents)),
        "Unsafe filesystem path",
    )
    return path


def read_package(root, expected):
    root = checked_path(root)
    raw = checked_path(root / "dataset_manifest.json").read_bytes()
    require(sha(raw) == expected, "Dataset manifest digest mismatch")
    manifest = parse_json(raw)
    require(set(manifest["sha256"]) == FILES, "Unexpected package paths")
    require(
        {p.name for p in root.iterdir()}
        == {n.split("/")[0] for n in FILES} | {"dataset_manifest.json"},
        "Unexpected package entry",
    )
    for variant in VARIANTS:
        require(
            {p.name for p in checked_path(root / variant).iterdir()}
            == {"ranking.json", "annotations.json"},
            "Unexpected variant files",
        )
    files = {}
    for name in sorted(FILES):
        raw = checked_path(root / name).read_bytes()
        require(sha(raw) == manifest["sha256"][name], "Package file digest mismatch")
        files[name] = raw
    require(
        files["primary/annotations.json"] == files["sensitivity/annotations.json"],
        "Reference extraction files differ",
    )
    return manifest, files


def model_manifests():
    require(
        digest(REVISION) == REVISED and digest(FROZEN) == REFERENCE_DIGEST,
        "Frozen model manifest mismatch",
    )
    require(sha(checked_path(ARCHIVE).read_bytes()) == ARCHIVE_SHA, "Historical ZIP mismatch")
    require(verify_archive() == REFERENCE_DIGEST, "Historical archive mismatch")
    revised = verify_revision(REVISION)
    return parse_json(FROZEN.read_bytes()), revised


def select(row, keys):
    return {k: row[k] for k in keys}


def scoring_input(data, labels):
    return dict(
        jobs=[select(j, ("id", "text", "title")) for j in data["jobs"]],
        candidates=[select(c, ("id", "text", "years", "role")) for c in data["candidates"]],
        annotations={
            k: [select(r, ("id", "text")) for r in labels[k]]
            for k in ("requirements", "roles", "experience")
        },
    )


def transitions(data, manifest):
    a, b = (data[v] for v in VARIANTS)
    require(
        a["jobs"] == b["jobs"]
        and [{k: v for k, v in c.items() if k != "grades"} for c in a["candidates"]]
        == [{k: v for k, v in c.items() if k != "grades"} for c in b["candidates"]],
        "Ranking sources or source order differ",
    )
    counts, changes = Counter(), []
    for primary, secondary in zip(a["candidates"], b["candidates"], strict=True):
        for j in a["jobs"]:
            key = j["id"]
            old, new = secondary["grades"][key], primary["grades"][key]
            counts[old, new] += 1
            if old != new:
                changes.append((primary["id"], key, old, new, (old >= 2) != (new >= 2)))
    require(
        [dict(old=i, new=j, count=n) for (i, j), n in sorted(counts.items())]
        == manifest["all_transitions"],
        "Transition totals differ",
    )
    require(
        sorted(changes)
        == sorted(
            (r["candidate_id"], r["job_id"], r["old"], r["new"], r["threshold_crossing"])
            for r in manifest["changed_pairs"]
        ),
        "Changed judgments differ",
    )


def near(left, right):
    if type(left) in (int, float) and type(right) in (int, float):
        return math.isclose(left, right, rel_tol=0, abs_tol=1e-12)
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(near(left[k], right[k]) for k in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(near(a, b) for a, b in zip(left, right, strict=True))
    return left == right


def validate():
    manifest, files = read_package(PACKAGE, MANIFEST)
    plan = parse_json(files["evaluation_plan.json"])
    review = parse_json(files["review_provenance.json"])
    require(
        plan["primary_variant"] == "primary"
        and plan["sensitivity_variant"] == "sensitivity"
        and plan["stage"] == "pre-prediction",
        "Reference designation mismatch",
    )
    require(
        manifest["independent"] is review["independent"] is False
        and manifest["agreement"] == review["agreement"] == "unmeasured"
        and review["ai_reviewed"]["total"] == review["human_population"] == 335
        and review["human_completed_total"] == 0,
        "Review provenance mismatch",
    )
    data, ceilings = {}, {}
    for v, source, distribution in zip(
        VARIANTS,
        ("15c4-ai-review-proposal-1.0", "15c2-prediction-blind-annotation-1.0"),
        ([127, 92, 10, 11], [101, 114, 14, 11]),
        strict=True,
    ):
        d = validate_dataset(parse_json(files[v + "/ranking.json"]), "holdout")
        counts = Counter(g for c in d["candidates"] for g in c["grades"].values())
        require(
            d["version"] == manifest["variants"][v]["source"] == source
            and [counts[i] for i in range(4)]
            == manifest["variants"][v]["grade_counts_0_to_3"]
            == distribution,
            "Variant identity or population mismatch",
        )
        data[v] = d
        ceilings[v] = label_statistics(d)
        require(near(ceilings[v], plan["label_only_statistics"][v]), "Label ceilings mismatch")
    transitions(data, manifest)
    d = data["primary"]
    labels = validate_annotations(
        parse_json(files["primary/annotations.json"]), "holdout", HYBRIDS[-1]
    )
    groups = [g for r in labels["requirements"] for g in r["groups"]]
    require(
        [
            len(d["candidates"]),
            len(d["jobs"]),
            *(len(labels[k]) for k in ("requirements", "roles", "experience")),
            len(groups),
            sum(len(g["mentions"]) for g in groups),
            sum(len(g["mentions"]) > 1 for g in groups),
        ]
        == [12, 20, 40, 30, 25, 63, 69, 6],
        "Population mismatch",
    )
    for k, n in (("candidates", 6), ("jobs", 10)):
        require(
            Counter(r["language"] for r in d[k]) == {"en": n, "tr": n}
            and len({r["family"] for r in d[k]}) == n * 2,
            "Family population mismatch",
        )
    require(
        plan["extraction"]["role_sets"] == [dict(n=30, exclude=[]), dict(n=29, exclude=[OVERLAP])]
        and OVERLAP in {r["id"] for r in labels["roles"]},
        "Role overlap treatment mismatch",
    )
    check_holdout_sources(d, labels)
    _, catalog = catalogs(HYBRIDS[-1])
    for c in d["candidates"]:
        catalog.resolve(c["role"])
        profile(select(c, ("text", "years")))
    for j in d["jobs"]:
        require(job(j["text"], j["title"], j["id"]).external_id == j["id"], "Unstable job identity")
    old, revised = model_manifests()
    for m, version, h in ((old, "1.1.0", REFERENCE_DIGEST), (revised, "1.2.0", REVISED)):
        binding = manifest["models"][version]
        require(
            binding["sha256"] == h
            and binding["profile"] == m["profile"]
            and binding["weights"] == m["selected_weights"]
            and all(binding[k] == m[k] for k in ("tfidf", "semantic", "training_corpus")),
            "Model binding mismatch",
        )
    return dict(
        data=data,
        labels=labels,
        plan=plan,
        review=review,
        manifest=manifest,
        ceilings=ceilings,
        runtime=revised["state"]["runtime"],
        python=revised["state"]["python"],
    )
