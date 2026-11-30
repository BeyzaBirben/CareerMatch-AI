import math
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import get_args

from careermatch.evaluation.experiment import configured, ordering
from careermatch.evaluation.holdout import publish
from careermatch.evaluation.reference import ROOT, parse_json
from careermatch.matching.embeddings.config import MODEL_NAME, MODEL_REVISION
from careermatch.matching.hybrid.enhanced import catalogs
from careermatch.matching.hybrid.models import Category, Components, RankingBasis, RequirementKind
from careermatch.matching.hybrid.scoring import combine

from . import profiles
from .inputs import (
    ARCHIVE_SHA,
    MANIFEST,
    OUTPUT,
    checked_path,
    encoded,
    require,
    scoring_input,
    sha,
    validate,
)
from .measures import HYBRIDS, METHODS, VARIANTS, comparisons, coverage, extraction, ranking
from .profiles import E5_MANIFEST, TFIDF_SHA, generate


def implementation():
    paths = [ROOT / "scripts/evaluate_exploratory.py", *Path(__file__).parent.glob("*.py")]
    return {p.name: sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in paths}


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def validate_snapshot(snap, bundle):
    data, labels = bundle["data"]["primary"], bundle["labels"]
    jobs = {r["id"] for r in data["jobs"]}
    candidates = {r["id"] for r in data["candidates"]}
    require(
        set(snap) == {"rankings", "extraction"}
        and set(snap["rankings"]) == set(METHODS)
        and set(snap["extraction"]) == set(HYBRIDS),
        "Incomplete prediction snapshot",
    )
    for m, rankings in snap["rankings"].items():
        require(set(rankings) == candidates, "Candidate pool mismatch")
        for rows in rankings.values():
            scores = {r["id"]: r["score"] for r in rows}
            require(set(scores) == jobs and len(rows) == len(jobs), "Incomplete or duplicate jobs")
            require(
                all(
                    (s is None or number(s) and (-1 if m == "E5" else 0) <= s <= 1)
                    for s in scores.values()
                ),
                "Invalid ranking score",
            )
            require(list(scores) == ordering(scores), "Order violates tie policy")
            for r in rows:
                keys = {"id", "score"}
                if m in HYBRIDS:
                    keys.update(("basis", "weight", "evaluated", "components"))
                    comp = r["components"]
                    require(
                        set(comp) == set(Components.model_fields)
                        and all(x is None or number(x) and 0 <= x <= 1 for x in comp.values()),
                        "Invalid hybrid components",
                    )
                    weights = bundle["plan"][
                        "legacy_weights" if m == "legacy" else "experimental_weights"
                    ]
                    score, weight, _ = combine(Components(**comp), configured(weights))
                    used = {k for k, v in comp.items() if v is not None}
                    basis = (
                        ("retrieval_and_structured" if len(used) > 1 else "retrieval_only")
                        if "retrieval" in used
                        else ("structured_only" if used else "unscorable")
                    )
                    require(
                        number(r["weight"])
                        and abs(r["weight"] - weight) < 1e-12
                        and r["basis"] == basis
                        and basis in get_args(RankingBasis)
                        and (
                            score is None
                            and r["score"] is None
                            or score is not None
                            and r["score"] is not None
                            and abs(score - r["score"]) < 1e-12
                        ),
                        "Inconsistent hybrid evidence",
                    )
                    require(
                        isinstance(r["evaluated"], list)
                        and set(r["evaluated"]) <= set(get_args(RequirementKind))
                        and len(set(r["evaluated"])) == len(r["evaluated"]),
                        "Invalid evidence kinds",
                    )
                require(set(r) == keys, "Unexpected ranking fields")
    taxonomy, catalog = catalogs(HYBRIDS[-1])
    skill_names, role_ids = {s.name for s in taxonomy.skills}, {r.id for r in catalog.roles}
    for output in snap["extraction"].values():
        require(
            set(output) == {"requirements", "roles", "experience"}
            and all(set(records) == {r["id"] for r in labels[k]} for k, records in output.items()),
            "Extraction population mismatch",
        )
        for groups in output["requirements"].values():
            require(isinstance(groups, list), "Invalid predicted groups")
            for g in groups:
                require(
                    set(g) == {"category", "skills"}
                    and g["category"] in get_args(Category)
                    and isinstance(g["skills"], list)
                    and g["skills"]
                    and set(g["skills"]) <= skill_names,
                    "Invalid predicted group",
                )
        require(
            all(r is None or r in role_ids for r in output["roles"].values()),
            "Invalid predicted role",
        )
        for row in output["experience"].values():
            require(
                set(row) == {"kind", "minimum", "maximum"}
                and row["kind"]
                in {"unknown", "specific", "general", "preferred", "alternative", "uncertain"}
                and all(x is None or number(x) and x >= 0 for x in (row["minimum"], row["maximum"]))
                and (
                    row["maximum"] is None
                    or row["minimum"] is not None
                    and row["minimum"] <= row["maximum"]
                ),
                "Invalid predicted experience",
            )


def provenance(b):
    return dict(
        dataset_manifest_sha256=MANIFEST,
        files=b["manifest"]["sha256"],
        models=b["manifest"]["models"],
        historical_archive=ARCHIVE_SHA,
        tfidf_artifact_sha256=TFIDF_SHA,
        e5=dict(name=MODEL_NAME, revision=MODEL_REVISION, manifest=E5_MANIFEST, device="cpu"),
        python=b["python"],
        runtime=b["runtime"] | {"matplotlib": version("matplotlib")},
        implementation=implementation(),
        methodology={
            k: b["review"][k]
            for k in (
                "methodology",
                "independent",
                "agreement",
                "second_review",
                "ai_reviewed",
                "human_completed_total",
                "human_population",
                "overlap_audit",
                "ambiguities",
            )
        },
        protocol={k: v for k, v in b["plan"].items() if k != "label_only_statistics"},
    )


def document(b, snap, elapsed):
    require(number(elapsed) and elapsed >= 0, "Invalid elapsed time")
    validate_snapshot(snap, b)
    ranks = snap["rankings"]
    results = {v: ranking(b["data"][v], ranks, b["ceilings"][v]) for v in VARIANTS}
    excluded = b["plan"]["extraction"]["role_sets"][1]["exclude"]
    fingerprints = {m: sha(encoded([ranks[m], snap["extraction"].get(m)])) for m in METHODS}
    return dict(
        schema_version="exploratory-1",
        status="AI-assisted synthetic exploratory",
        provenance=provenance(b),
        predictions=snap,
        method_sha256=fingerprints,
        metrics=results,
        ceilings=b["ceilings"],
        paired=comparisons(results, b["plan"]),
        extraction={m: extraction(b["labels"], snap["extraction"][m], excluded) for m in HYBRIDS},
        evidence=coverage(b["data"]["primary"], ranks),
        execution=dict(prediction_seconds=elapsed, workers=2, device="cpu"),
    )


def verified(raw, b):
    envelope = parse_json(raw)
    result = envelope["result"]
    require(
        set(envelope) == {"sha256", "result"} and sha(encoded(result)) == envelope["sha256"],
        "Result checksum mismatch",
    )
    rebuilt = document(b, result["predictions"], result["execution"]["prediction_seconds"])
    require(encoded(result) == encoded(rebuilt), "Result schema, provenance or metrics mismatch")
    return result


def run():
    path = checked_path(OUTPUT / "result.json")
    require(not path.exists(), "Final result already exists")
    b = validate()
    before = provenance(b)
    start = perf_counter()
    snap = generate(scoring_input(b["data"]["primary"], b["labels"]), b["manifest"]["models"])
    result = document(b, snap, perf_counter() - start)
    payload = encoded(dict(result=result, sha256=sha(encoded(result))))
    verified(payload, b)

    def unchanged():
        checked_path(path)
        require(
            encoded(provenance(validate())) == encoded(before), "Inputs changed before publication"
        )
        profiles.resources()

    publish(path, payload, unchanged)


def verify():
    raw = checked_path(OUTPUT / "result.json").read_bytes()
    bundle = validate()
    profiles.resources()
    return verified(raw, bundle)
