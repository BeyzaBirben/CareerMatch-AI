import argparse
import hashlib
import json
import statistics
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from careermatch.matching.corpus import prepare_corpus
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.config import MODEL_REVISION
from careermatch.matching.embeddings.validation import offline_inference
from careermatch.matching.evaluation import DEFAULT_FIXTURES, PROJECT_ROOT, load_evaluation_fixtures
from careermatch.matching.hybrid import HybridMatch, HybridRanker, HybridRankingConfig, Weights
from careermatch.matching.hybrid.models import Components, EvidenceAssessment, RetrievalComponent
from careermatch.matching.hybrid.scoring import combine
from careermatch.matching.metrics import retrieval_metrics
from careermatch.matching.models import ModelMetadata, TfidfConfig
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.planning import SearchPreferences
from careermatch.schemas import CandidateProfile, CanonicalJob

DEV = PROJECT_ROOT / "tests/fixtures/hybrid/development.json"
OUTPUT = PROJECT_ROOT / "data/processed/hybrid_evaluation"
FINGERPRINTS = {
    "training": "e4c6cb71a8499c87217948ff509d57bff306e6c090ff4357e6b34add7f3182c9",
    "shared": "7b6b117f2b5bd1107f8fa69c144b49282d2596afccc87ffbc4df0eb9782f34a6",
    "development": "5ca51de7254303345b2ded7050d2a46235046aa52240aa3af9453a3acb145d28",
}


def fingerprints() -> dict[str, str]:
    paths = {
        "training": DEFAULT_FIXTURES / "training.json",
        "shared": DEFAULT_FIXTURES / "evaluation.json",
        "development": DEV,
    }
    found = {}
    for key, path in paths.items():
        raw = path.read_bytes()
        found[key] = hashlib.sha256(raw).hexdigest()
        lf = raw.replace(b"\r\n", b"\n")
        expected_bytes = lf if key == "development" else lf.replace(b"\n", b"\r\n")
        if hashlib.sha256(expected_bytes).hexdigest() != FINGERPRINTS[key]:
            raise ValueError("Benchmark content differs from the frozen fixtures.")
    return found


@dataclass(frozen=True, repr=False)
class Case:
    identifier: str
    language: str
    profile: CandidateProfile
    preferences: SearchPreferences
    jobs: tuple[CanonicalJob, ...]
    labels: dict[str, int]


def load_cases(suite: str) -> tuple[Case, ...]:
    fingerprints()
    if suite == "shared":
        _, cases, _ = load_evaluation_fixtures()
        return tuple(
            Case(
                c.id,
                c.language_pair,
                CandidateProfile(source_file_type="pdf", clean_text=c.candidate_text),
                SearchPreferences(),
                c.canonical_jobs(),
                c.relevance,
            )
            for c in cases
        )
    if suite != "development":
        raise ValueError("Unknown evaluation suite.")
    data = json.loads(DEV.read_text("utf-8"))
    pools = {
        lang: tuple(
            CanonicalJob(
                **job[lang],
                source="demo",
                external_id=job["id"],
                source_state="demo",
                description_quality=job["quality"],
                years_required=job["years_required"],
                required_skills=job["required_skills"],
                preferred_skills=job["preferred_skills"],
                fetched_at=datetime(2026, 11, 24, tzinfo=UTC),
            )
            for job in data["jobs"]
        )
        for lang in ("en", "tr")
    }
    return tuple(
        Case(
            c["id"],
            c["language_pair"],
            CandidateProfile(
                source_file_type="docx",
                clean_text=c["text"],
                years_experience=c["years"],
                confirmed_skills=c["confirmed"],
            ),
            SearchPreferences(
                selected_roles=[c["role"]] if c["role"] else [], excluded_skills=c["excluded"]
            ),
            pools[c["language_pair"].split("_")[1]],
            c["grades"],
        )
        for c in data["cases"]
    )


def variants() -> dict[str, HybridRankingConfig]:
    default = HybridRankingConfig()
    configs = {"F_hybrid": default, "neutral": HybridRankingConfig(missing_policy="neutral_half")}
    configs["observed_weight"] = HybridRankingConfig(missing_policy="observed_weight")
    for name, values in {
        "C_rrf": (1, 0, 0, 0),
        "D_skills": (0.5, 0.35, 0, 0),
        "E_experience": (0.5, 0.35, 0.1, 0),
        "retrieval_focused": (0.65, 0.25, 0.05, 0.05),
        "skill_focused": (0.35, 0.50, 0.10, 0.05),
    }.items():
        normalized = {k: v / sum(values) for k, v in zip(Weights.model_fields, values, strict=True)}
        configs[name] = HybridRankingConfig(weights=Weights(**normalized))
    return configs


def metrics(ids: list[str], labels: dict[str, int]) -> dict[str, float]:
    if len(ids) != len(labels) or set(ids) != set(labels):
        raise ValueError("Ranking does not cover the judgment pool.")
    primary = retrieval_metrics(ids, labels, k=3)
    result = {
        "p1": retrieval_metrics(ids, labels, k=1).precision_at_k,
        "p3": primary.precision_at_k,
        "r3": primary.recall_at_k,
        "mrr": primary.mrr,
        "ndcg3": primary.ndcg_at_k,
    }
    if len(ids) >= 5:
        at_five = retrieval_metrics(ids, labels, k=5)
        result.update(r5=at_five.recall_at_k, ndcg5=at_five.ndcg_at_k)
    return result


def aggregate(records: list[dict]) -> dict:
    names = records[0]["methods"]
    return {
        name: {
            metric: statistics.mean(values)
            for metric in sorted({k for row in records for k in row["methods"][name]["metrics"]})
            if (
                values := [
                    row["methods"][name]["metrics"][metric]
                    for row in records
                    if metric in row["methods"][name]["metrics"]
                ]
            )
        }
        for name in names
    }


def measure_case(case: Case, results: tuple[HybridMatch, ...], configs: dict) -> dict:
    raw = {
        "A_tfidf": {r.job.external_id: r.retrieval.lexical for r in results},
        "B_e5": {r.job.external_id: r.retrieval.semantic for r in results},
    }
    for name, config in configs.items():
        raw[name] = {
            r.job.external_id: (
                r.final_score if name == "F_hybrid" else combine(r.components, config)[0]
            )
            for r in results
        }
    methods = {}
    for name, values in raw.items():
        ids = sorted(values, key=lambda key: (values[key] is None, -(values[key] or 0), key))
        methods[name] = {"ranking": ids, "metrics": metrics(ids, case.labels)}
        if name == "observed_weight":
            methods[name]["scores"] = values
    if methods["F_hybrid"]["ranking"] != [r.job.external_id for r in results]:
        raise ValueError("Evaluator differs from production ordering.")
    diagnostics = {
        r.job.external_id: {
            "final": r.final_score,
            "retrieval": r.retrieval.model_dump(),
            "components": r.components.model_dump(),
            "skills": r.skills.model_dump(),
            "quality": r.quality.model_dump(),
            "evidence_assessment": r.evidence_assessment.model_dump(mode="json"),
            "codes": r.reason_codes,
        }
        for r in results
    }
    return {
        "id": case.identifier,
        "language_pair": case.language,
        "grades": case.labels,
        "methods": methods,
        "diagnostics": diagnostics,
    }


def evaluate(ranker: HybridRanker, suite: str, *, ablation: bool = False) -> dict:
    if not ranker.encoder.real_model or ranker.encoder.config.model_revision != MODEL_REVISION:
        raise ValueError("Real approved local E5 required for quality evaluation.")
    corpus, _, _ = load_evaluation_fixtures()
    _, metadata = prepare_corpus(
        corpus, ranker.baseline.limits, casing=ranker.baseline.config.casing
    )
    if (
        ranker.baseline.metadata.corpus != metadata
        or ranker.baseline.config != TfidfConfig()
        or ranker.config != HybridRankingConfig()
    ):
        raise ValueError("Incompatible baseline or hybrid configuration.")
    configs = variants()
    if not ablation:
        configs = {name: configs[name] for name in ("C_rrf", "F_hybrid")}
    cases = load_cases(suite)
    records = []
    indexes = {}
    missing = Counter()
    for case in cases:
        key = tuple(case.jobs)
        if key not in indexes:
            indexes[key] = ranker.build_index(case.jobs)
        rows = ranker.rank(case.profile, indexes[key], preferences=case.preferences, top_k=len(key))
        records.append(measure_case(case, rows, configs))
        missing.update(
            k for row in rows for k, v in row.components.model_dump().items() if v is None
        )
    report = {
        "version": "hybrid_evaluation_v2",
        "suite": suite,
        "synthetic_only": True,
        "real_model_verified": True,
        "fixture_hashes": fingerprints(),
        "evaluated_cases": len(cases),
        "invalid_cases": 0,
        "excluded_cases": 0,
        "scored_pairs": sum(len(c.jobs) for c in cases),
        "missing_component_counts": {k: missing[k] for k in ranker.config.weights.model_dump()},
        "configs": {k: v.model_dump() for k, v in configs.items()},
        "models": {
            "tfidf": ranker.baseline.metadata.model_dump(),
            "e5_revision": MODEL_REVISION,
            "semantic_id": ranker.encoder.model_id,
            "semantic_config": ranker.encoder.config.model_dump(mode="json"),
            "tfidf_config": ranker.baseline.config.model_dump(),
            "dependencies": {
                **ranker.encoder.runtime_versions,
                "scikit-learn": version("scikit-learn"),
                "numpy": version("numpy"),
                "pydantic": version("pydantic"),
            },
        },
        "aggregate": aggregate(records),
        "by_language": {},
        "cases": records,
        "taxonomy": ranker.extractor.taxonomy.version,
        "role_catalog": ranker.catalog.version,
    }
    for lang in sorted({c.language for c in cases}):
        group = [row for row in records if row["language_pair"] == lang]
        report["by_language"][lang] = {"cases": len(group), "aggregate": aggregate(group)}
    validate_report(report, cases)
    return report


def validate_report(report: dict, cases: tuple[Case, ...]) -> None:
    records = report["cases"]
    configs = variants()
    recorded = report["configs"]
    allowed = {"C_rrf", "F_hybrid"}
    version = report.get("version")
    configurations = set(configs) - (
        {"observed_weight"} if version == "hybrid_evaluation_v1" else set()
    )
    if set(recorded) not in (allowed, configurations) or any(
        cfg != configs[name].model_dump() for name, cfg in recorded.items()
    ):
        raise ValueError("Incompatible evaluation configurations.")
    corpus, _, _ = load_evaluation_fixtures()
    baseline = TfidfBaseline()
    _, training = prepare_corpus(corpus, baseline.limits, casing=baseline.config.casing)
    models = report["models"]
    if (
        ModelMetadata.model_validate(models["tfidf"]).corpus != training
        or models["tfidf_config"] != baseline.config.model_dump(mode="json")
        and models["tfidf_config"] != baseline.config.model_dump()
        or models["semantic_config"]["model_revision"] != MODEL_REVISION
        or report["excluded_cases"] != 0
        or report["invalid_cases"] != 0
        or report["synthetic_only"] is not True
    ):
        raise ValueError("Incompatible evaluation provenance.")
    if (
        version not in ("hybrid_evaluation_v1", "hybrid_evaluation_v2")
        or report["real_model_verified"] is not True
        or report["models"]["e5_revision"] != MODEL_REVISION
        or report["fixture_hashes"] != fingerprints()
        or len(records) != len(cases)
        or report["evaluated_cases"] != len(cases)
        or report["aggregate"] != aggregate(records)
    ):
        raise ValueError("Incompatible evaluation report.")
    for row, case in zip(records, cases, strict=True):
        if (row["id"], row["language_pair"], row["grades"]) != (
            case.identifier,
            case.language,
            case.labels,
        ):
            raise ValueError("Incompatible evaluation judgments.")
        methods = row["methods"]
        if set(methods) != {"A_tfidf", "B_e5", *recorded} or set(row["diagnostics"]) != set(
            case.labels
        ):
            raise ValueError("Incompatible methods or diagnostics.")
        channels = {k: {} for k in methods}
        for key, details in row["diagnostics"].items():
            retrieval = RetrievalComponent.model_validate(details["retrieval"])
            components = Components.model_validate(details["components"])
            if version == "hybrid_evaluation_v2":
                EvidenceAssessment.model_validate(details["evidence_assessment"])
                if (
                    details["quality"]["configured_weights"]
                    != configs["F_hybrid"].weights.model_dump()
                ):
                    raise ValueError("Incorrect original component weights.")
            if components.retrieval != retrieval.score:
                raise ValueError("Inconsistent retrieval diagnostics.")
            channels["A_tfidf"][key] = retrieval.lexical
            channels["B_e5"][key] = retrieval.semantic
            for name in recorded:
                channels[name][key] = combine(components, configs[name])[0]
            if details["final"] != channels["F_hybrid"][key]:
                raise ValueError("Inconsistent hybrid score.")
        for name, method in methods.items():
            values = channels[name]
            if name == "observed_weight" and method["scores"] != values:
                raise ValueError("Incorrect observed-weight scores.")
            order = sorted(values, key=lambda key: (values[key] is None, -(values[key] or 0), key))
            if method["ranking"] != order or method["metrics"] != metrics(order, case.labels):
                raise ValueError("Reported metrics differ from rankings.")
    groups = {
        lang: [r for r in records if r["language_pair"] == lang]
        for lang in {case.language for case in cases}
    }
    expected = {
        lang: {"cases": len(rows), "aggregate": aggregate(rows)} for lang, rows in groups.items()
    }
    if report["by_language"] != expected:
        raise ValueError("Inconsistent language aggregates.")


def save(report: dict, output: Path) -> None:
    output = output.resolve()
    if not output.is_relative_to(OUTPUT.resolve()) or output.suffix != ".json":
        raise ValueError("Select a JSON path under the hybrid evaluation directory.")
    payload = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        handle.write(payload)


def main(*, ablation: bool = False) -> int:
    parser = argparse.ArgumentParser(description="Local synthetic hybrid evaluation.")
    parser.add_argument(
        "--suite",
        choices=("shared", "development"),
        default="development" if ablation else "shared",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    destination = args.output or OUTPUT / (args.suite + ("_ablation" if ablation else "") + ".json")
    with offline_inference():
        corpus, _, _ = load_evaluation_fixtures()
        ranker = HybridRanker(TfidfBaseline().fit(corpus), SemanticEncoder())
        report = evaluate(ranker, args.suite, ablation=ablation)
        save(report, destination)
    print(json.dumps(report["aggregate"], sort_keys=True))
    return 0
