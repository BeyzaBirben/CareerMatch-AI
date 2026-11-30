import json
import platform
from importlib.metadata import version

from careermatch.evaluation.protocol import digest
from careermatch.evaluation.reference import FIXTURES, OUTPUT, ROOT, load, parse_json
from careermatch.matching.embeddings.config import MODEL_REVISION
from careermatch.matching.hybrid.evaluation import fingerprints

FROZEN = ROOT / "configs/quality_freeze.json"
REVISION = ROOT / "configs/quality_freeze_15b1.json"
REFERENCE_DIGEST = "019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0"
COMPARISON = OUTPUT / "development-15b1.json"


def state():
    paths = sorted((ROOT / "src/careermatch").rglob("*.py")) + [
        ROOT / p
        for p in (
            "configs/skills_taxonomy.json",
            "configs/job_roles.json",
            "configs/quality_protocol.json",
            "scripts/evaluate_model_quality.py",
            "tests/fixtures/tfidf/training.json",
            "docs/EVALUATION_ANNOTATION_GUIDE.md",
            "docs/EVALUATION_PROTOCOL.md",
        )
    ]
    paths += [
        FIXTURES / "development.json",
        FIXTURES / "annotations.json",
        FIXTURES / "diagnostics-1.2.json",
    ]
    return {
        "files": {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
        "python": platform.python_version(),
        "runtime": {
            p: version(p)
            for p in (
                "numpy",
                "scipy",
                "scikit-learn",
                "torch",
                "transformers",
                "sentence-transformers",
                "pydantic",
                "safetensors",
            )
        },
        "e5_revision": MODEL_REVISION,
        "historical_files": fingerprints(),
    }


def freeze():
    result = load(OUTPUT / "development.json")
    if result["state"] != state() or result["split"] != "development":
        raise ValueError("Development measurements are stale")
    sel = result["selection"]
    manifest = {
        "stage": "frozen-development",
        "reference": load(ROOT / "configs/quality_protocol.json")["reference"],
        "state": result["state"],
        "profile": "experimental-1.1.0",
        "selected_weights": list(sel["weights"].values()),
        "legacy_weights": [0.50, 0.35, 0.10, 0.05],
        "rrf": [0.4, 0.6, 10],
        "candidate_policy": "labelled_contact_header_v1",
        "skills": "1.1.0",
        "roles": "1.1.0",
        "requirements": "context_v1.1",
        "experience": "bounds_v1.1",
        "training_corpus": result["tfidf"]["corpus"]["fingerprint"],
        "tfidf": result["tfidf"]["model_id"],
        "semantic": result["semantic_id"],
        "development_metrics": result["models"][sel["candidate"]],
        "selection": sel,
        "development_report_sha256": digest(OUTPUT / "development.json"),
    }
    if FROZEN.exists():
        raise ValueError(
            "A freeze already exists; preserve it and version subsequent studies separately"
        )
    with FROZEN.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def verify():
    frozen = load(FROZEN)
    if frozen["stage"] != "frozen-development" or frozen["state"] != state():
        raise ValueError("Frozen code, data or dependencies differ")
    protocol = load(ROOT / "configs/quality_protocol.json")
    index = int(frozen["selection"]["candidate"].removeprefix("weights_"))
    if not 0 <= index < len(protocol["weights"]) or frozen["rrf"] != [0.4, 0.6, 10]:
        raise ValueError("Unknown frozen configuration")
    if frozen["selected_weights"] != protocol["weights"][index] or frozen[
        "selected_weights"
    ] != list(frozen["selection"]["weights"].values()):
        raise ValueError("Selected weights differ from frozen protocol")
    return frozen


def original():
    if digest(FROZEN) != REFERENCE_DIGEST:
        raise ValueError("Original manifest changed")
    return load(FROZEN)


def verify_revision(path, raw=None):
    manifest = parse_json(raw if raw is not None else path.read_bytes())
    old = original()
    if (
        manifest["stage"] != "corrected-development-v1"
        or manifest["parent_sha256"] != REFERENCE_DIGEST
        or manifest["state"] != state()
    ):
        raise ValueError("Corrected freeze mismatch")
    if any(
        manifest[k] != old[k]
        for k in (
            "tfidf",
            "training_corpus",
            "semantic",
            "selected_weights",
            "rrf",
            "candidate_policy",
            "reference",
        )
    ):
        raise ValueError("Approved model resources or weights changed")
    safeguards = {
        "requirement_precision",
        "role_precision",
        "false_mandatory",
        "contact_stability",
        "recall",
        "gain_over_legacy",
        "retained_quality",
    }
    if set(manifest["guardrails"]) != safeguards or any(
        type(v) is not bool for v in manifest["guardrails"].values()
    ):
        raise ValueError("Invalid quality safeguards")
    expected = "experimental-1.2.0" if all(manifest["guardrails"].values()) else old["profile"]
    version = expected.split("-")[1]
    if (
        manifest.get("infrastructure") != "reviewed-inputs-2"
        or manifest.get("requirements") != "context-" + version
        or manifest.get("experience") != "bounds-" + version
        or manifest.get("skills") != version
        or manifest.get("roles") != "1.1.0"
    ):
        raise ValueError("Incorrect frozen component versions")
    if not COMPARISON.is_file():
        raise ValueError("Missing corrected comparison report")
    report = load(COMPARISON)
    if (
        digest(COMPARISON) != manifest["comparison_sha256"]
        or report["selected"] != expected
        or report["profiles"][expected]["ranking"] != manifest["development_metrics"]
        or report["guardrails"] != manifest["guardrails"]
        or report["state"] != manifest["state"]
    ):
        raise ValueError("Comparison report differs from freeze")
    if manifest["profile"] != expected or manifest["e5_revision"] != old["state"]["e5_revision"]:
        raise ValueError("Frozen profile differs from selection")
    return manifest


def freeze_revision():
    from careermatch.evaluation.holdout import publish

    old = original()
    run = load(COMPARISON)
    if run["state"] != state():
        raise ValueError("Comparison is stale")
    selected = run["selected"]
    suffix = selected.split("-")[1]
    manifest = {
        k: old[k]
        for k in (
            "reference",
            "tfidf",
            "training_corpus",
            "semantic",
            "selected_weights",
            "rrf",
            "candidate_policy",
        )
    }
    manifest.update(
        stage="corrected-development-v1",
        parent_sha256=REFERENCE_DIGEST,
        state=run["state"],
        profile=selected,
        requirements="context-" + suffix,
        experience="bounds-" + suffix,
        skills=suffix,
        roles="1.1.0",
        infrastructure="reviewed-inputs-2",
        e5_revision=old["state"]["e5_revision"],
        guardrails=run["guardrails"],
        rationale=(
            "Fixed inherited weights. Apply development safeguards and the "
            "NDCG margin against the previously selected profile."
        ),
        development_metrics=run["profiles"][selected]["ranking"],
        comparison_sha256=digest(COMPARISON),
    )
    payload = (json.dumps(manifest, indent=2) + "\n").encode()
    publish(REVISION, payload, lambda: verify_revision(REVISION, payload))
    return verify_revision(REVISION)
