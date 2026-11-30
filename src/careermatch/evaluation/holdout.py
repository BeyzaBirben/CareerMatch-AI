import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from careermatch.evaluation.annotations import validate_annotations
from careermatch.evaluation.experiment import evaluate, summarize
from careermatch.evaluation.freeze import verify_revision
from careermatch.evaluation.protocol import check_holdout_sources, metrics, validate_dataset
from careermatch.evaluation.reference import job, parse_json, profile
from careermatch.matching.embeddings.validation import offline_inference
from careermatch.matching.hybrid.enhanced import catalogs

NAMES = ("ranking.json", "annotations.json", "review.json")
METHODS = {"A_tfidf", "B_e5", "C_rrf", "D_legacy", "E_enhanced", "weights_0"}
Unit = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Count = Annotated[int, Field(ge=0)]
Text = Annotated[str, Field(min_length=1)]


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, str_strip_whitespace=True
    )


class Agreement(Strict):
    method: Text
    value: float = Field(ge=-1, le=1)
    judgments: int = Field(gt=0)
    annotators: int = Field(ge=2)


class Review(Strict):
    manifest_sha256: Hash
    independent: bool
    blind_to_predictions: bool
    families_reviewed: bool
    adjudicated: bool
    reviewer_protocol: Text
    agreement: Literal["unmeasured"] | Agreement

    @model_validator(mode="after")
    def reviewed(self):
        if not all(
            (self.independent, self.blind_to_predictions, self.families_reviewed, self.adjudicated)
        ):
            raise ValueError("Independent adjudicated review required")
        return self


class PRF(Strict):
    tp: Count
    fp: Count
    fn: Count
    precision: Unit
    recall: Unit
    f1: Unit


class RoleMetrics(Strict):
    accuracy: Unit
    macro_f1: Unit
    assigned_precision: Unit
    incorrect_assignment_rate: Unit
    coverage: Unit
    per_role: dict[str, PRF]


class YearsMetrics(Strict):
    kind_accuracy: Unit
    minimum_exact: Unit
    range_exact: Unit | None
    numeric_mae: float | None = Field(ge=0)
    numeric_comparable: Count
    per_kind: dict[str, PRF]


class Extraction(Strict):
    groups: PRF
    categories: dict[str, PRF]
    macro_f1: Unit
    skill_detection: PRF
    spans: PRF
    alternatives: PRF
    false_mandatory_rate: float = Field(ge=0)
    roles: RoleMetrics
    experience: YearsMetrics
    confusion: list[tuple[str, str, Count]]


class Coverage(Strict):
    retrieval_only: Unit
    available_weight: Unit
    assessable: Unit
    skills: Unit
    role: Unit
    experience: Unit


class Stability(Strict):
    max_delta: Unit
    mean_delta: Unit
    overlap5: Unit
    order_changed: Unit
    rho: float = Field(ge=-1, le=1)
    evidence_changed: float = Field(ge=0)


class Case(Strict):
    id: Text
    family: Text
    role: Text
    years: float | None = Field(ge=0)
    orders: dict[str, list[str]]
    metrics: dict[str, dict[str, Unit]]


class Result(Strict):
    schema_version: Literal["holdout-2"]
    split: Literal["holdout"]
    manifest_sha256: Hash
    input_sha256: dict[str, Hash]
    review: Review
    profile: Text
    tfidf: Hash
    semantic: Hash
    selected_weights: list[Unit] = Field(min_length=4, max_length=4)
    jobs: int = Field(gt=0)
    pairs: int = Field(gt=0)
    cases: list[Case] = Field(min_length=1)
    models: dict[str, dict[str, Unit]]
    language: dict[str, dict[str, dict[str, Unit]]]
    extraction: dict[str, Extraction]
    coverage_top10: dict[str, Coverage]
    stability: dict[str, Stability]
    runtime_seconds: float = Field(ge=0)
    paired_mean: float = Field(ge=-1, le=1)
    paired_ci95: list[float] = Field(min_length=2, max_length=2)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def preflight(directory, manifest):
    manifest_bytes = manifest.read_bytes()
    frozen = verify_revision(manifest, manifest_bytes)
    raw = {name: (directory / name).read_bytes() for name in NAMES}
    review = Review.model_validate(parse_json(raw["review.json"]))
    if review.manifest_sha256 != sha(manifest_bytes):
        raise ValueError("Reviewer manifest digest mismatch")
    data = validate_dataset(parse_json(raw["ranking.json"]), "holdout")
    _, catalog = catalogs(frozen["profile"])
    for candidate in data["candidates"]:
        catalog.resolve(candidate["role"])
        profile(candidate)
    for row in data["jobs"]:
        record = job(row["text"], row["title"], row["id"])
        if record.external_id != row["id"]:
            raise ValueError("Job identity changes during normalization")
    labels = validate_annotations(parse_json(raw["annotations.json"]), "holdout", frozen["profile"])
    check_holdout_sources(data, labels)
    return frozen, data, labels, review, {k: sha(v) for k, v in raw.items()}


def publish(path, payload, check):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        check()
        os.link(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def result_document(run, data, frozen, hashes, review, elapsed):
    candidates = {c["id"]: c for c in data["candidates"]}
    jobs = {j["id"]: j["language"] for j in data["jobs"]}
    if (
        set(hashes) != set(NAMES)
        or run["candidates"] != len(candidates)
        or run["jobs"] != len(jobs)
    ):
        raise ValueError("Incomplete input binding")
    if (
        run["split"] != "holdout"
        or run["pairs"] != len(candidates) * len(jobs)
        or run["tfidf"]["model_id"] != frozen["tfidf"]
        or run["semantic_id"] != frozen["semantic"]
    ):
        raise ValueError("Scoring context mismatch")
    cases = []
    aggregates = {}
    directions = {}
    if [c["id"] for c in run["cases"]] != list(candidates):
        raise ValueError("Incomplete candidate results")
    for row in run["cases"]:
        c = candidates[row["id"]]
        if set(row["orders"]) != METHODS:
            raise ValueError("Incomplete model results")
        detail = {}
        for method, order in row["orders"].items():
            detail[method] = metrics(order, c["grades"])
            aggregates.setdefault(method, []).append(dict(family=c["family"], **detail[method]))
            for lang in set(jobs.values()):
                subset = [k for k in order if jobs[k] == lang]
                score = metrics(subset, {k: c["grades"][k] for k in subset})
                directions.setdefault(c["language"] + "_" + lang, {}).setdefault(method, []).append(
                    dict(family=c["family"], **score)
                )
        cases.append(
            dict(
                id=c["id"],
                family=c["family"],
                role=c["role"],
                years=c["years"],
                orders=row["orders"],
                metrics=detail,
            )
        )
    if {k: summarize(v) for k, v in aggregates.items()} != run["models"] or {
        d: {k: summarize(v) for k, v in methods.items()} for d, methods in directions.items()
    } != run["language"]:
        raise ValueError("Aggregate metrics differ from judged orders")
    for key in ("extraction", "coverage_top10", "stability"):
        if set(run[key]) != {"legacy", "enhanced"}:
            raise ValueError("Missing profile measurements")
    extraction = {}
    for key, values in run["extraction"].items():
        extraction[key] = {
            **values,
            "confusion": [tuple(v) for v in values["confusion"]],
            "roles": {k: v for k, v in values["roles"].items() if k != "examples"},
        }
    return Result(
        schema_version="holdout-2",
        split="holdout",
        manifest_sha256=review.manifest_sha256,
        input_sha256=hashes,
        review=review,
        profile=frozen["profile"],
        tfidf=frozen["tfidf"],
        semantic=frozen["semantic"],
        selected_weights=frozen["selected_weights"],
        jobs=len(jobs),
        pairs=run["pairs"],
        cases=cases,
        models=run["models"],
        language=run["language"],
        extraction=extraction,
        coverage_top10=run["coverage_top10"],
        stability=run["stability"],
        runtime_seconds=elapsed,
        paired_mean=run["paired"]["mean"],
        paired_ci95=run["paired"]["ci95"],
    )


def score_private(directory, manifest, output):
    frozen, data, labels, review, hashes = preflight(directory, manifest)
    if output.exists():
        raise FileExistsError("Output path occupied; inspect existing file separately")
    start = perf_counter()
    with offline_inference():
        run = evaluate(data, labels, frozen)
    doc = result_document(run, data, frozen, hashes, review, perf_counter() - start)
    payload = doc.model_dump_json(indent=2).encode("utf8") + b"\n"

    Result.model_validate_json(payload)

    def unchanged():
        raw = manifest.read_bytes()
        if sha(raw) != review.manifest_sha256 or any(
            sha((directory / n).read_bytes()) != h for n, h in hashes.items()
        ):
            raise ValueError("Reviewed input changed during scoring")
        verify_revision(manifest, raw)

    publish(output, payload, unchanged)
    return doc
