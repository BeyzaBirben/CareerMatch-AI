import argparse
import hashlib
import json
import os
import statistics
import sys
from contextlib import closing
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from careermatch.matching.corpus import load_approved_training_corpus
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.hybrid import HybridRanker, HybridRankingConfig
from careermatch.matching.hybrid.evidence_policy import order_entries
from careermatch.matching.hybrid.models import Components, EvidenceAssessment, QualificationEvidence
from careermatch.matching.metrics import retrieval_metrics
from careermatch.matching.persistence import DEFAULT_ARTIFACT_ROOT, load_baseline
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.planning import SearchPreferences
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.schemas import CanonicalJob, SearchFilters
from careermatch.services import (
    CandidateService,
    ModelResources,
    RecommendationOptions,
    RecommendationService,
)
from careermatch.services.resources import BASELINE_ID
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.ui.report import download
from careermatch.ui.session import Workflow
from scripts.benchmark_storage import SyntheticBackend, listing
from scripts.offline.sitecustomize import check_network
from scripts.recommendation_demo import resume

ROOT = Path(__file__).resolve().parents[1]
DEV_FIXTURE = ROOT / "tests/fixtures/ranking/evidence_policy_dev.json"
CMP_FIXTURE = ROOT / "tests/fixtures/ranking/evidence_policy_comparison.json"
NOW = datetime(2026, 12, 15, tzinfo=UTC)
POLICIES = (
    ("legacy", "legacy", None),
    ("coverage_adjusted_0.25", "coverage_adjusted", {"alpha": 0.25}),
    ("evidence_aware_0.30", "evidence_aware", {"prior": 0.50, "shrinkage": 0.30}),
    ("evidence_grouped_0.50", "evidence_grouped", {"positive_threshold": 0.50}),
)
DEV_VARIANTS = (
    ("legacy", "legacy", None),
    ("coverage_adjusted_0.15", "coverage_adjusted", {"alpha": 0.15}),
    ("coverage_adjusted_0.25", "coverage_adjusted", {"alpha": 0.25}),
    ("coverage_adjusted_0.50", "coverage_adjusted", {"alpha": 0.50}),
    ("evidence_aware_0.25", "evidence_aware", {"prior": 0.50, "shrinkage": 0.25}),
    ("evidence_aware_0.30", "evidence_aware", {"prior": 0.50, "shrinkage": 0.30}),
    ("evidence_aware_0.50", "evidence_aware", {"prior": 0.50, "shrinkage": 0.50}),
    ("evidence_grouped_0.50", "evidence_grouped", {"positive_threshold": 0.50}),
    ("evidence_grouped_0.00", "evidence_grouped", {"positive_threshold": 0.00}),
)
SMOKE_CANDIDATES = (
    (
        "en_backend_2y",
        "en",
        "Backend Developer",
        2.0,
        "Built Python, Django, PostgreSQL and Redis services.",
    ),
    (
        "en_frontend_jr_1y",
        "en",
        "Frontend Developer",
        1.0,
        "Built React, TypeScript and Vue.js interfaces.",
    ),
    (
        "en_ml_unk",
        "en",
        "Machine Learning Engineer",
        None,
        "Developed Machine Learning and Deep Learning models with Python and PyTorch.",
    ),
    (
        "tr_data_3y",
        "tr",
        "Data Analyst",
        3.0,
        "SQL, Python ve Pandas ile veri analizi ve kohort raporları geliştirdim.",
    ),
    (
        "tr_mobile_0y",
        "tr",
        "Mobile Developer",
        0.0,
        "Flutter ve Dart kullanarak mobil uygulamalar geliştirdim.",
    ),
)


def load_tfidf():
    path = DEFAULT_ARTIFACT_ROOT / (BASELINE_ID + ".json")
    if path.is_file():
        return load_baseline(path, trusted_root=DEFAULT_ARTIFACT_ROOT)
    return TfidfBaseline().fit(load_approved_training_corpus())


def build_jobs(data):
    return tuple(
        CanonicalJob(
            source="demo",
            source_state="demo",
            external_id=item["id"],
            title=item["title"],
            description=item["description"],
            description_quality=item["quality"],
            fetched_at=NOW,
        )
        for item in data["jobs"]
    )


def build_candidate(service, entry):
    analysis = service.analyze_resume(*resume(entry["lang"], entry["text"]), language=entry["lang"])
    assert analysis.status == "ready", analysis.status
    profile = analysis.profile
    if entry["years"] is not None:
        profile = profile.model_copy(update={"years_experience": float(entry["years"])})
    prefs = SearchPreferences(
        selected_roles=(entry["role"],),
        accepted_detected_skills=analysis.extraction.detected_skills,
        filters=SearchFilters(max_results=50),
    )
    return profile, prefs


def evaluate_pool(fixture_path, variants, directory, use_e5):
    data = json.loads(fixture_path.read_text(encoding="utf8"))
    backend = None if use_e5 else SyntheticBackend()
    encoder = SemanticEncoder(backend=backend)
    baseline = load_tfidf()
    ranker = HybridRanker(baseline, encoder, HybridRankingConfig())
    jobs = build_jobs(data)
    job_meta = {f"demo:{item['id']}": item for item in data["jobs"]}
    index = ranker.build_index(jobs)
    reversed_index = ranker.build_index(tuple(reversed(jobs)))
    candidate_service = CandidateService()

    summary = {
        "dataset": data["metadata"]["dataset"],
        "encoder": "local_e5" if use_e5 else "synthetic_test_backend",
        "semantic_model_id": encoder.model_id,
        "tfidf_model_id": baseline.metadata.model_id,
        "candidates": len(data["candidates"]),
        "jobs": len(jobs),
        "variants": {},
    }

    prepared_candidates = [
        (entry, *build_candidate(candidate_service, entry)) for entry in data["candidates"]
    ]

    legacy_ranks_by_candidate = {}
    for label, policy, params in variants:
        per_candidate = {}
        all_ndcg5, all_ndcg10, all_p5, all_p10, all_r10, all_mrr = [], [], [], [], [], []
        by_lang = {"en": [], "tr": []}
        low_info_top5 = 0
        high_info_irrel_top5 = 0
        shortfall_top5 = 0
        no_qual_top1 = 0
        no_qual_top5 = 0
        top1_tiers = {}
        top5_tiers = {}
        rank_changes = 0
        tie_deterministic = True

        for entry, profile, prefs in prepared_candidates:
            matches = ranker.rank(
                profile,
                index,
                top_k=len(jobs),
                preferences=prefs,
                as_of=NOW,
                ordering_policy=policy,
                ordering_parameters=params,
            )
            shuffled_matches = ranker.rank(
                profile,
                reversed_index,
                top_k=len(jobs),
                preferences=prefs,
                as_of=NOW,
                ordering_policy=policy,
                ordering_parameters=params,
            )
            if [m.job_identity for m in matches] != [m.job_identity for m in shuffled_matches]:
                tie_deterministic = False

            ranking = [m.job_identity for m in matches]
            grades = {f"demo:{jid}": grade for jid, grade in entry["grades"].items()}
            m5 = retrieval_metrics(ranking, grades, k=5)
            m10 = retrieval_metrics(ranking, grades, k=10)
            all_ndcg5.append(m5.ndcg_at_k)
            all_ndcg10.append(m10.ndcg_at_k)
            all_p5.append(m5.precision_at_k)
            all_p10.append(m10.precision_at_k)
            all_r10.append(m10.recall_at_k)
            all_mrr.append(m10.mrr)
            by_lang[entry["lang"]].append(
                {
                    "ndcg5": m5.ndcg_at_k,
                    "ndcg10": m10.ndcg_at_k,
                    "p5": m5.precision_at_k,
                    "p10": m10.precision_at_k,
                    "r10": m10.recall_at_k,
                    "mrr": m10.mrr,
                }
            )

            if label == "legacy":
                legacy_ranks_by_candidate[entry["id"]] = {
                    m.job_identity: m.rank for m in matches
                }

            top5 = matches[:5]
            top1_tier = matches[0].qualification_evidence.tier
            top1_tiers[top1_tier] = top1_tiers.get(top1_tier, 0) + 1
            if not matches[0].qualification_evidence.has_assessable_qualification:
                no_qual_top1 += 1
            for m in top5:
                t = m.qualification_evidence.tier
                top5_tiers[t] = top5_tiers.get(t, 0) + 1
                if not m.qualification_evidence.has_assessable_qualification:
                    no_qual_top5 += 1
                meta = job_meta[m.job_identity]
                ext_id = m.job.external_id
                if meta.get("low_info") and entry["grades"][ext_id] >= 2:
                    low_info_top5 += 1
                if meta.get("high_info_irrelevant") and entry["grades"][ext_id] == 0:
                    high_info_irrel_top5 += 1
                if "EXPERIENCE_SHORTFALL" in m.qualification_evidence.negative_signals:
                    shortfall_top5 += 1

            changed = sum(
                1
                for m in matches
                if m.rank != legacy_ranks_by_candidate[entry["id"]][m.job_identity]
            )
            rank_changes += changed

            per_candidate[entry["id"]] = {
                "lang": entry["lang"],
                "ndcg5": round(m5.ndcg_at_k, 6),
                "ndcg10": round(m10.ndcg_at_k, 6),
                "p5": round(m5.precision_at_k, 6),
                "p10": round(m10.precision_at_k, 6),
                "r10": round(m10.recall_at_k, 6),
                "mrr": round(m10.mrr, 6),
                "top5": [
                    {
                        "rank": m.rank,
                        "legacy_rank": m.legacy_rank,
                        "id": m.job.external_id,
                        "title": m.job.title,
                        "grade": entry["grades"][m.job.external_id],
                        "legacy_score": (
                            round(m.final_score, 6) if m.final_score is not None else None
                        ),
                        "ordering_score": (
                            round(m.ordering_score, 6) if m.ordering_score is not None else None
                        ),
                        "available_weight": round(m.quality.available_weight, 4),
                        "tier": m.qualification_evidence.tier,
                        "reasons": list(m.ordering_reasons),
                    }
                    for m in top5
                ],
            }

        def mean_lang(lang, key, table=by_lang):
            vals = [x[key] for x in table[lang]]
            return round(statistics.mean(vals), 6) if vals else None

        summary["variants"][label] = {
            "policy": policy,
            "parameters": params or {},
            "ndcg5": round(statistics.mean(all_ndcg5), 6),
            "ndcg10": round(statistics.mean(all_ndcg10), 6),
            "p5": round(statistics.mean(all_p5), 6),
            "p10": round(statistics.mean(all_p10), 6),
            "r10": round(statistics.mean(all_r10), 6),
            "mrr": round(statistics.mean(all_mrr), 6),
            "by_lang": {
                lang: {
                    k: mean_lang(lang, k)
                    for k in ("ndcg5", "ndcg10", "p5", "p10", "r10", "mrr")
                }
                for lang in ("en", "tr")
            },
            "low_info_relevant_in_top5": low_info_top5,
            "high_info_irrelevant_in_top5": high_info_irrel_top5,
            "experience_shortfall_in_top5": shortfall_top5,
            "no_qualification_in_top1": no_qual_top1,
            "no_qualification_in_top5": no_qual_top5,
            "top1_tiers": top1_tiers,
            "top5_tiers": top5_tiers,
            "rank_positions_changed_vs_legacy": rank_changes,
            "deterministic_tie_order": tie_deterministic,
            "per_candidate": per_candidate,
        }
    return summary


def run_e5_smoke(directory):
    data = json.loads(CMP_FIXTURE.read_text(encoding="utf8"))
    repo = JobRepository(
        Database(StorageConfig(path=directory / "smoke_e5.sqlite3", mode="demo")), now=lambda: NOW
    )
    repo.db.initialize()
    specs = []
    for idx, item in enumerate(data["jobs"], 1):
        spec = listing(idx, NOW, item["description"])
        job = spec.job.model_copy(update={"title": item["title"]})
        specs.append(spec.model_copy(update={"job": job}))
    repo.upsert(specs)
    repo.observe(
        [StatusEntry(id=i, status="active", checked_at=NOW) for i in range(1, len(specs) + 1)]
    )

    candidate_service = CandidateService()
    resources = ModelResources(repo, demo_backend=None)
    output = {"jobs": len(specs), "candidates": {}}
    with closing(RecommendationService(repo, resources=resources)) as service:
        for key, lang, role, years, text in SMOKE_CANDIDATES:
            analysis = candidate_service.analyze_resume(*resume(lang, text), language=lang)
            assert analysis.status == "ready"
            prefs = SearchPreferences(
                selected_roles=(role,),
                accepted_detected_skills=analysis.extraction.detected_skills,
                filters=SearchFilters(max_results=len(specs)),
            )
            policy_runs = {}
            base_skills = analysis.extraction.detected_skills
            for label, policy, _ in POLICIES:
                options = RecommendationOptions(
                    mode="local",
                    language=lang,
                    years_experience=years,
                    ordering_policy=policy,
                )
                result = service.recommend(analysis.profile, prefs, options)
                assert result.status == "success" and result.sync.attempts == 0
                assert analysis.extraction.detected_skills == base_skills
                flow = Workflow(
                    analysis=analysis,
                    preferences=prefs,
                    options=options,
                    result=result,
                    generated=NOW,
                )
                payload = download(flow, "demo", service, f"{key}-{policy}")()
                with ZipFile(BytesIO(payload)) as archive:
                    manifest = json.loads(archive.read("manifest.json"))
                    assert manifest["ordering_policy"] == policy
                    assert manifest["sha256"] == {
                        name: hashlib.sha256(archive.read(name)).hexdigest()
                        for name in manifest["included"]
                    }
                    assert "job_descriptions.json" not in archive.namelist()
                    rows = json.loads(archive.read("recommendations.json"))
                    assert len(rows) == len(result.recommendations)
                    for row, item in zip(rows, result.recommendations, strict=True):
                        assert row["identity"] == item.identity
                        assert row["relative_score"] == item.relative_score
                        assert row["ordering_policy"] == item.ordering_policy
                        assert row["ordering_score"] == item.ordering_score
                        assert row["legacy_rank"] == item.legacy_rank
                policy_runs[label] = {
                    "models": result.model_ids,
                    "timings_ordering_policy": result.seconds.get("ordering_policy"),
                    "top5": [
                        {
                            "rank": r.rank,
                            "legacy_rank": r.legacy_rank,
                            "identity": r.identity,
                            "title": r.title,
                            "relative_score": (
                                round(r.relative_score, 6)
                                if r.relative_score is not None
                                else None
                            ),
                            "ordering_score": (
                                round(r.ordering_score, 6)
                                if r.ordering_score is not None
                                else None
                            ),
                            "available_weight": round(r.quality.available_weight, 4),
                            "tier": (
                                r.qualification_evidence.tier
                                if r.qualification_evidence
                                else None
                            ),
                            "reasons": list(r.ordering_reasons),
                            "explanation_sample": r.explanation[:180],
                        }
                        for r in result.recommendations[:5]
                    ],
                }
            output["candidates"][key] = {
                "detected_skills": list(base_skills),
                "policies": policy_runs,
            }
    return output


def run_perf(repeats=50):
    items = []
    for idx in range(224):
        has_qual = idx % 3 != 0
        comp = Components(
            retrieval=0.5 + ((idx % 10) * 0.04),
            skills=(0.2 + (idx % 5) * 0.2) if has_qual else None,
            experience=1.0 if idx % 2 == 0 and has_qual else None,
            role=1.0 if idx % 4 != 3 else 0.0,
        )
        cov = (
            0.50
            + (0.35 if comp.skills is not None else 0.0)
            + (0.10 if comp.experience is not None else 0.0)
            + (0.05 if comp.role is not None else 0.0)
        )
        score = min(
            1.0,
            (
                0.50 * comp.retrieval
                + 0.35 * (comp.skills or 0.0)
                + 0.10 * (comp.experience or 0.0)
                + 0.05 * (comp.role or 0.0)
            )
            / cov,
        )
        tier = "structured_qualification_evidence" if has_qual else "text_and_role_only"
        req_ev = (
            "positive_observed"
            if has_qual and idx % 6 != 0
            else ("insufficient_positive_evidence" if has_qual else "not_assessable")
        )
        assess = EvidenceAssessment(
            ranking_basis=(
                "retrieval_and_structured"
                if has_qual or comp.role is not None
                else "retrieval_only"
            ),
            description_quality="full",
            evaluated_requirements=("required_skills",) if has_qual else (),
            positively_supported=("required_skills",) if req_ev == "positive_observed" else (),
            requirement_evidence=req_ev,
        )
        qual = QualificationEvidence(
            tier=tier,
            has_assessable_qualification=has_qual,
            positive_signals=("TEXTUAL_RETRIEVAL_AVAILABLE",),
            negative_signals=(),
            unassessable_signals=(),
            unassessable_components=(),
        )
        items.append((idx, f"jobicy:{idx}", score, cov, assess, qual))

    measured = {}
    for label, policy, params in POLICIES:
        runs = []
        for _ in range(repeats):
            start = perf_counter()
            ordered = order_entries(items, policy, params)
            runs.append(perf_counter() - start)
            assert len(ordered) == 224
        measured[label] = {
            "items": len(items),
            "repeats": repeats,
            "min_ms": round(min(runs) * 1000.0, 4),
            "median_ms": round(statistics.median(runs) * 1000.0, 4),
            "max_ms": round(max(runs) * 1000.0, 4),
        }
    return measured


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("dev", "comparison", "e5-smoke", "perf"), required=True)
    parser.add_argument("--encoder", choices=("test", "e5"), default="e5")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()

    with TemporaryDirectory(prefix="cm-task17g-") as root:
        directory = Path(root)
        os.environ["CAREERMATCH_DENIAL_LOG"] = str(directory / "network.log")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        sys.addaudithook(check_network)
        if options.mode == "dev":
            result = evaluate_pool(DEV_FIXTURE, DEV_VARIANTS, directory, options.encoder == "e5")
        elif options.mode == "comparison":
            result = evaluate_pool(CMP_FIXTURE, POLICIES, directory, options.encoder == "e5")
        elif options.mode == "e5-smoke":
            result = run_e5_smoke(directory)
        else:
            result = run_perf()
        assert not Path(os.environ["CAREERMATCH_DENIAL_LOG"]).exists()

    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if options.output:
        options.output.parent.mkdir(parents=True, exist_ok=True)
        options.output.write_text(payload, encoding="utf8")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
