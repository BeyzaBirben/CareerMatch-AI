from collections import defaultdict
from statistics import mean, median, pstdev
from time import perf_counter

import numpy as np

from careermatch.evaluation.extraction import extraction
from careermatch.evaluation.protocol import metrics
from careermatch.evaluation.reference import ROOT, job, load, profile
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.config import MODEL_REVISION
from careermatch.matching.embeddings.validation import _peak_working_set
from careermatch.matching.hybrid import HybridRanker, HybridRankingConfig, Weights
from careermatch.matching.hybrid.enhanced import EnhancedRanker
from careermatch.matching.hybrid.scoring import combine
from careermatch.matching.persistence import DEFAULT_ARTIFACT_ROOT, load_baseline
from careermatch.planning import SearchPreferences
from careermatch.services.resources import BASELINE_ID

PROTOCOL = ROOT / "configs/quality_protocol.json"


def configured(weights):
    return HybridRankingConfig(
        weights=Weights(**dict(zip(Weights.model_fields, weights, strict=True)))
    )


def ordering(scores):
    return sorted(scores, key=lambda k: (scores[k] is None, -(scores[k] or 0), k))


def family_mean(records, key):
    grouped = defaultdict(list)
    for row in records:
        grouped[row["family"]].append(row[key])
    return mean(mean(v) for v in grouped.values())


def summarize(records):
    return {key: family_mean(records, key) for key in records[0] if key not in ("family", "id")}


def interval(values, protocol):
    rng = np.random.default_rng(protocol["seed"])
    samples = rng.choice(values, size=(protocol["resamples"], len(values)), replace=True).mean(
        axis=1
    )
    return {
        "mean": mean(values),
        "sd": pstdev(values),
        "groups": len(values),
        "ci95": np.percentile(samples, [2.5, 97.5]).tolist(),
        "differences": values,
    }


def sensitivity(original, changed):
    a = {r.job.external_id: r for r in original}
    b = {r.job.external_id: r for r in changed}
    deltas = [
        abs(a[k].final_score - b[k].final_score)
        for k in a
        if a[k].final_score is not None and b[k].final_score is not None
    ]
    k = min(5, len(a))
    return {
        "max_delta": max(deltas, default=0),
        "mean_delta": mean(deltas) if deltas else 0,
        "overlap5": len(set(list(a)[:k]) & set(list(b)[:k])) / k,
        "order_changed": int(list(a) != list(b)),
        "rho": 1 - 6 * sum((a[j].rank - b[j].rank) ** 2 for j in a) / (len(a) * (len(a) ** 2 - 1))
        if len(a) > 1
        else 1,
        "evidence_changed": sum(a[j].evidence_assessment != b[j].evidence_assessment for j in a),
    }


def coverage(rows):
    return {
        "retrieval_only": mean(
            r.evidence_assessment.ranking_basis == "retrieval_only" for r in rows
        ),
        "available_weight": mean(r.quality.available_weight for r in rows),
        "assessable": mean(bool(r.evidence_assessment.evaluated_requirements) for r in rows),
        **{
            key: mean(getattr(r.components, key) is not None for r in rows)
            for key in ("skills", "role", "experience")
        },
    }


def scores_for(legacy, enhanced, configs, development):
    old = {r.job.external_id: r for r in legacy}
    values = defaultdict(dict)
    for r in enhanced:
        key = r.job.external_id
        d = old[key]
        for name, val in (
            ("A_tfidf", d.retrieval.lexical),
            ("B_e5", d.retrieval.semantic),
            ("C_rrf", d.retrieval.score),
            ("D_legacy", d.final_score),
            ("E_enhanced", r.final_score),
        ):
            values[name][key] = val
        for name, config in configs.items():
            values[name][key] = combine(r.components, config)[0]
        if not development:
            continue
        for name, val in (
            ("clean_tfidf", r.retrieval.lexical),
            ("clean_e5", r.retrieval.semantic),
            ("clean_rrf", r.retrieval.score),
        ):
            values[name][key] = val
        for name, changes in (
            ("no_skills", {"skills": None}),
            ("no_experience", {"experience": None}),
            ("no_role", {"role": None}),
            ("legacy_query", {"retrieval": d.components.retrieval}),
            ("legacy_roles", {"role": d.components.role}),
            (
                "legacy_requirements",
                {"skills": d.components.skills, "experience": d.components.experience},
            ),
        ):
            values[name][key] = combine(
                r.components.model_copy(update=changes), HybridRankingConfig()
            )[0]
        for name, rank, weight in (
            ("no_lexical", r.retrieval.semantic_tied_rank, r.retrieval.semantic_weight),
            ("no_semantic", r.retrieval.lexical_tied_rank, r.retrieval.lexical_weight),
        ):
            score = (
                (11 / (10 + rank) if name == "no_lexical" or r.retrieval.lexical > 0 else 0)
                if weight
                else None
            )
            values[name][key] = combine(
                r.components.model_copy(update={"retrieval": score}), HybridRankingConfig()
            )[0]
    return values


def guardrails(out, protocol):
    old, new = (out["extraction"][key] for key in ("legacy", "enhanced"))
    return {
        "requirement_precision": new["categories"]["required"]["precision"]
        >= old["categories"]["required"]["precision"] - protocol["precision_margin"],
        "role_precision": new["roles"]["assigned_precision"]
        >= old["roles"]["assigned_precision"] - protocol["precision_margin"],
        "false_mandatory": new["false_mandatory_rate"]
        <= old["false_mandatory_rate"] + protocol["max_false_mandatory_increase"],
        "contact_stability": out["stability"]["enhanced"]["max_delta"]
        <= out["stability"]["legacy"]["max_delta"] + 1e-12,
    }


def approved_resources():
    start = perf_counter()
    baseline = load_baseline(DEFAULT_ARTIFACT_ROOT / (BASELINE_ID + ".json"))
    if baseline.metadata.model_id != BASELINE_ID:
        raise ValueError("Unexpected lexical model identity")
    baseline_s = perf_counter() - start
    start = perf_counter()
    encoder = SemanticEncoder()
    encoder_s = perf_counter() - start
    if not encoder.real_model or encoder.config.model_revision != MODEL_REVISION:
        raise ValueError("Approved real local encoder required")
    return baseline, encoder, baseline_s, encoder_s


def evaluate(data, annotations, frozen=None, *, comparison=False):
    development = frozen is None
    if (development or comparison) != (data["split"] == "development") or (
        comparison and not frozen
    ):
        raise ValueError("Evaluation mode does not match split")
    protocol = load(PROTOCOL)
    baseline, encoder, baseline_s, encoder_s = approved_resources()
    enhanced_type = EnhancedRanker
    if frozen and frozen["profile"] == "experimental-1.2.0":
        from careermatch.matching.hybrid.revised import RevisedRanker

        enhanced_type = RevisedRanker
    enhanced_config = configured(frozen["selected_weights"]) if frozen else HybridRankingConfig()
    rankers = {
        "legacy": HybridRanker(baseline, encoder),
        "enhanced": enhanced_type(baseline, encoder, enhanced_config),
    }
    if frozen and (
        encoder.model_id != frozen["semantic"] or baseline.metadata.model_id != frozen["tfidf"]
    ):
        raise ValueError("Loaded model identities differ from frozen manifest")
    vectors = protocol["weights"] if development else [frozen["selected_weights"]]
    configs = {f"weights_{i}": configured(w) for i, w in enumerate(vectors)}
    jobs = [job(j["text"], j["title"], j["id"]) for j in data["jobs"]]
    langs = {j["id"]: j["language"] for j in data["jobs"]}
    indexes = {}
    stages = {}
    observations = defaultdict(list)
    for name, ranker in rankers.items():
        stages[name] = {}
        indexes[name] = ranker.build_index(jobs, timings=stages[name])
        stages[name]["cumulative_job_cache"] = encoder.cache.statistics()
        for item in jobs:
            for step, method, value in (
                ("requirement_interpretation", ranker.interpreter.interpret, item),
                ("role_recognition", ranker.role_for, item.title),
            ):
                start = perf_counter()
                method(value)
                observations[name + "_" + step].append(perf_counter() - start)
            if name == "enhanced":
                start = perf_counter()
                ranker.interpreter.experience(item.description, ranker.extractor)
                observations["enhanced_experience_interpretation"].append(perf_counter() - start)
    by_method = defaultdict(list)
    directions = defaultdict(lambda: defaultdict(list))
    sens = defaultdict(list)
    cov = defaultdict(list)
    cases = []
    for case in data["candidates"]:
        info = {k: case[k] for k in ("id", "family")}
        ranks = {}
        detail = {}
        for name, ranker in rankers.items():
            args = {
                "top_k": len(jobs),
                "preferences": SearchPreferences(selected_roles=[case["role"]]),
            }
            prepared = profile(case)
            for step, operation, argument in (
                ("query_preparation", ranker.retrieval_input, prepared),
                ("skill_extraction", ranker.extractor.extract, prepared.clean_text),
            ):
                start = perf_counter()
                operation(argument)
                observations[name + "_" + step].append(perf_counter() - start)
            times = {}
            start = perf_counter()
            rows = ranker.rank(prepared, indexes[name], timings=times, **args)
            times["rank_complete"] = perf_counter() - start
            for key, val in times.items():
                observations[name + "_" + key].append(val)
            if len(rows) != len(jobs):
                raise ValueError("Incomplete evaluation ranking")
            ranks[name] = rows
            variant = ranker.rank(profile(case, True), indexes[name], **args)
            sens[name].append(dict(info, **sensitivity(rows, variant)))
            cov[name].append(dict(info, **coverage(rows[:10])))
            detail[name] = [
                {
                    "id": r.job.external_id,
                    "score": r.final_score,
                    "weight": r.quality.available_weight,
                    "basis": r.evidence_assessment.ranking_basis,
                    "grade": case["grades"][r.job.external_id],
                    "role": r.components.role,
                    "experience": r.components.experience,
                    "skills": r.components.skills,
                }
                for r in rows
            ]
        orders = {}
        for method, values in scores_for(
            ranks["legacy"], ranks["enhanced"], configs, development
        ).items():
            order = ordering(values)
            orders[method] = order
            by_method[method].append(dict(info, **metrics(order, case["grades"])))
            for lang in sorted(set(langs.values())):
                subset = [j for j in order if langs[j] == lang]
                directions[case["language"] + "_" + lang][method].append(
                    dict(info, **metrics(subset, {j: case["grades"][j] for j in subset}))
                )
        cases.append(
            dict(info, role=case["role"], years=case["years"], orders=orders, evidence=detail)
        )
    report = {
        "split": data["split"],
        "candidates": len(cases),
        "jobs": len(jobs),
        "pairs": len(cases) * len(jobs),
        "zero_relevant": sum(
            not any(v >= 2 for v in c["grades"].values()) for c in data["candidates"]
        ),
        "models": {k: summarize(v) for k, v in by_method.items()},
        "per_candidate": dict(by_method),
        "cases": cases,
        "language": {
            k: {m: summarize(v) for m, v in methods.items()} for k, methods in directions.items()
        },
        "stability": {
            k: summarize(v) | {"max_delta": max(row["max_delta"] for row in v)}
            for k, v in sens.items()
        },
        "coverage_top10": {k: summarize(v) for k, v in cov.items()},
        "extraction": {k: extraction(r, annotations, k == "enhanced") for k, r in rankers.items()},
        "timing": {
            "peak_process_bytes": _peak_working_set(),
            "tfidf_load": baseline_s,
            "e5_load": encoder_s,
            "index": stages,
            "warm": {
                k: {"n": len(v), "median": median(v), "sd": pstdev(v)}
                for k, v in observations.items()
            },
        },
        "tfidf": baseline.metadata.model_dump(mode="json"),
        "encoder": encoder.config.model_dump(mode="json"),
        "semantic_id": encoder.model_id,
    }
    if development:
        checks = guardrails(report, protocol)
        models = report["models"]
        base = models["D_legacy"]
        eligible = [
            k
            for k in configs
            if all(checks.values()) and models[k]["r10"] >= base["r10"] - protocol["recall_margin"]
        ]
        best = max((models[k]["ndcg5"] for k in eligible), default=-1)
        selected = next(
            (k for k in eligible if models[k]["ndcg5"] >= best - protocol["tie_margin"]),
            "weights_0",
        )
        report["selection"] = {
            "candidate": selected,
            "weights": configs[selected].weights.model_dump(),
            "guardrails": checks,
            "recommendation": "experimental_review"
            if selected in eligible
            and models[selected]["ndcg5"] > base["ndcg5"] + protocol["tie_margin"]
            else "retain_legacy",
        }
        folds = []
        for family in sorted({r["family"] for r in cases}):
            train = {
                name: summarize([r for r in by_method[name] if r["family"] != family])
                for name in [*configs, "D_legacy"]
            }
            admissible = [
                k
                for k in configs
                if all(checks.values())
                and train[k]["r10"] >= train["D_legacy"]["r10"] - protocol["recall_margin"]
            ]
            best = max((train[k]["ndcg5"] for k in admissible), default=-1)
            chosen = next(
                (k for k in admissible if train[k]["ndcg5"] >= best - protocol["tie_margin"]),
                "D_legacy",
            )
            folds.append(
                {
                    "family": family,
                    "weights": chosen,
                    "ndcg5": mean(r["ndcg5"] for r in by_method[chosen] if r["family"] == family),
                }
            )
        report["development_weight_folds"] = folds
    target = report["selection"]["candidate"] if development else "weights_0"
    grouped = defaultdict(list)
    for a, b in zip(by_method[target], by_method["D_legacy"], strict=True):
        grouped[a["family"]].append(a["ndcg5"] - b["ndcg5"])
    report["paired"] = interval([mean(x) for x in grouped.values()], protocol)
    return report
