import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import sys
from contextlib import closing
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from careermatch.matching.hybrid.requirements import RequirementInterpreter
from careermatch.planning import SearchPreferences
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.schemas import CanonicalJob, SearchFilters
from careermatch.services import (
    CandidateService,
    ModelResources,
    RecommendationOptions,
    RecommendationService,
)
from careermatch.skills import SkillExtractor
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.ui.evidence import gaps
from careermatch.ui.report import download
from careermatch.ui.session import Workflow
from scripts.benchmark_storage import SyntheticBackend, listing
from scripts.offline.sitecustomize import check_network
from scripts.recommendation_demo import resume

FIXTURE = (
    Path(__file__).resolve().parents[1] / "tests/fixtures/requirements/synthetic_comparison.json"
)
NOW = datetime(2026, 12, 1, tzinfo=UTC)
SCORED_SKILLS = {"required", "preferred"}
SYNTHETIC_CANDIDATES = (
    ("backend", "en", "Backend Developer", 2, "I built Python and SQL services on Docker."),
    (
        "machine-learning",
        "en",
        "Machine Learning Engineer",
        None,
        "I developed Machine Learning and Deep Learning models using Python and PyTorch.",
    ),
    (
        "data-analysis",
        "tr",
        "Data Analyst",
        3,
        "SQL ve Pandas ile veri analizi çalışmaları geliştirdim.",
    ),
    (
        "mobile",
        "tr",
        "Mobile Developer",
        0,
        "Mobil uygulamalar geliştirdim. Flutter ve Dart kullandım.",
    ),
)


def canonical_job(case):
    return CanonicalJob(
        source="demo",
        source_state="demo",
        external_id=case["id"],
        title=case["title"],
        description=case["description"],
        description_quality="full",
        fetched_at=NOW,
    )


def group_entries(items):
    return {(category, tuple(sorted(names))) for category, names in items}


def experience_entries(requirements):
    if hasattr(requirements, "experience"):
        return {
            (e.scope, e.kind, e.minimum_years, e.maximum_years, e.unit, tuple(sorted(e.skills)))
            for e in requirements.experience
        }
    if requirements.minimum_years is not None:
        return {
            (
                requirements.experience_scope,
                "mandatory",
                requirements.minimum_years,
                None,
                "years",
                (),
            ),
        }
    return set()


def references(case):
    return {
        (scope, kind, lo, hi, unit, tuple(sorted(skills)))
        for scope, kind, lo, hi, unit, skills in case["experience"]
    }


def metrics(pairs):
    true_pos = sum(len(expected & actual) for expected, actual in pairs)
    false_pos = sum(len(actual - expected) for expected, actual in pairs)
    false_neg = sum(len(expected - actual) for expected, actual in pairs)
    p_den = true_pos + false_pos
    r_den = true_pos + false_neg
    f_den = 2 * true_pos + false_pos + false_neg
    return {
        "tp": true_pos,
        "fp": false_pos,
        "fn": false_neg,
        "precision": true_pos / p_den if p_den else None,
        "recall": true_pos / r_den if r_den else None,
        "f1": 2 * true_pos / f_den if f_den else None,
        "exact_passages": sum(expected == actual for expected, actual in pairs),
    }


def has_general(evidence):
    minima = {
        e[2]
        for e in evidence
        if e[:2] in (("general", "mandatory"), ("general", "not_required")) and e[2] is not None
    }
    return next(iter(minima)) if len(minima) == 1 else None


def summarize(cases, parsed):
    group_pairs = [
        (
            group_entries(case["groups"]),
            group_entries((u.category, u.skills) for u in parsed[case["id"]].units),
        )
        for case in cases
    ]
    experience_pairs = [(references(c), experience_entries(parsed[c["id"]])) for c in cases]
    minima_pairs = [
        (
            has_general(references(case)),
            parsed[case["id"]].minimum_years
            if parsed[case["id"]].experience_scope == "general"
            else None,
        )
        for case in cases
    ]
    assessment = {}
    for name, predicate in (
        ("skills", lambda e: e[0] in SCORED_SKILLS),
        ("required", lambda e: e[0] == "required"),
        ("preferred", lambda e: e[0] == "preferred"),
        ("alternatives", lambda e: e[0] in SCORED_SKILLS and len(e[1]) > 1),
        ("uncertain", lambda e: e[0] == "uncertain"),
    ):
        pairs = [(set(filter(predicate, a)), set(filter(predicate, b))) for a, b in group_pairs]
        assessment[name] = metrics(pairs)
        if name == "skills":
            assessment[name]["expected_assessable"] = sum(bool(a) for a, _ in pairs)
            assessment[name]["predicted_assessable"] = sum(bool(b) for _, b in pairs)
            assessment[name]["correctly_empty"] = sum(not a and not b for a, b in pairs)
            assessment[name]["missed_assessable"] = sum(bool(a) and not b for a, b in pairs)
    assessment["experience"] = metrics(experience_pairs)
    for name, predicate in (
        ("preferred_experience", lambda e: e[1] == "preferred"),
        ("specific_experience", lambda e: e[0] == "specific"),
    ):
        assessment[name] = metrics(
            [(set(filter(predicate, a)), set(filter(predicate, b))) for a, b in experience_pairs]
        )
    assessment["general_minima"] = {
        "correct": sum(a == b for a, b in minima_pairs),
        "expected": sum(a is not None for a, _ in minima_pairs),
        "predicted": sum(b is not None for _, b in minima_pairs),
        "correct_numeric": sum(a is not None and a == b for a, b in minima_pairs),
        "false_numeric": sum(b is not None and a != b for a, b in minima_pairs),
        "correct_abstentions": sum(a is None and b is None for a, b in minima_pairs),
        "expected_zero": sum(a == 0 for a, _ in minima_pairs),
        "correct_zero": sum(a == 0 and b == 0 for a, b in minima_pairs),
    }
    return {"passages": len(cases), **assessment}


def interpret(cases, repeats):
    interpreter = RequirementInterpreter(SkillExtractor())
    jobs = [canonical_job(c) for c in cases]
    parsed = {case["id"]: interpreter.interpret(job) for case, job in zip(cases, jobs, strict=True)}
    workload = [jobs[i % len(jobs)] for i in range(224)]
    lengths = [len(job.description) for job in workload]
    times = []
    for _ in range(repeats):
        start = perf_counter()
        for job in workload:
            interpreter.interpret(job)
        times.append(perf_counter() - start)
    return {
        "metrics": {
            language: summarize(
                [case for case in cases if case["lang"] == language or language == "all"], parsed
            )
            for language in ("all", "en", "tr")
        },
        "cases": {
            case["id"]: parsed[case["id"]].model_dump(mode="json", exclude={"unknown"})
            for case in cases
        },
        "performance": {
            "descriptions": len(workload),
            "length_min": min(lengths),
            "length_median": statistics.median(lengths),
            "length_max": max(lengths),
            "runs_seconds": times,
            "median_seconds": statistics.median(times) if times else None,
            "python": platform.python_version(),
            "platform": platform.system(),
        },
    }


def check_scores(items):
    weights = {"retrieval": 0.50, "skills": 0.35, "experience": 0.10, "role": 0.05}
    for item in items:
        assert item.quality.configured_weights.model_dump() == weights
        retrieval = item.retrieval
        lexical = 0.0 if "LEXICAL_CHANNEL_UNINFORMATIVE" in retrieval.warnings else 0.40
        semantic = 0.0 if "SEMANTIC_CHANNEL_UNINFORMATIVE" in retrieval.warnings else 0.60
        total = lexical + semantic
        if total:
            assert math.isclose(retrieval.lexical_weight, lexical / total)
            assert math.isclose(retrieval.semantic_weight, semantic / total)
            score = retrieval.semantic_weight / (10 + retrieval.semantic_tied_rank)
            if retrieval.lexical > 0:
                score += retrieval.lexical_weight / (10 + retrieval.lexical_tied_rank)
            assert math.isclose(retrieval.score, min(1.0, 11 * score))
        else:
            assert retrieval.score is None
        scores = item.components.model_dump()
        used = {key: value for key, value in scores.items() if value is not None}
        available = math.fsum(weights[key] for key in used)
        assert math.isclose(item.quality.available_weight, available)
        expected = {key: weights[key] / available if key in used else 0 for key in weights}
        actual = item.quality.effective_weights.model_dump()
        assert all(math.isclose(actual[key], weight) for key, weight in expected.items())
        assert math.isclose(
            item.relative_score, math.fsum(expected[key] * value for key, value in used.items())
        )


def verify_archive(flow, service, report_id):
    with ZipFile(BytesIO(download(flow, "demo", service, report_id)())) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["sha256"] == {
            name: hashlib.sha256(archive.read(name)).hexdigest() for name in manifest["included"]
        }
        assert "job_descriptions.json" not in archive.namelist()
        rows = json.loads(archive.read("recommendations.json"))
        for row, item in zip(rows, flow.result.recommendations, strict=True):
            assert row["identity"] == item.identity and row["relative_score"] == item.relative_score
            assert row["requirements"]["minimum_years"] == item.requirements.minimum_years
        return len(rows)


def recommend(cases, directory, use_e5):
    repo = JobRepository(
        Database(StorageConfig(path=directory / "comparison.sqlite3", mode="demo")), now=lambda: NOW
    )
    repo.db.initialize()
    resources = ModelResources(repo, demo_backend=None if use_e5 else SyntheticBackend())
    specs = []
    for id_, case in enumerate(cases, 1):
        spec = listing(id_, NOW, case["description"])
        job = spec.job.model_copy(update={"title": case["title"]})
        specs.append(spec.model_copy(update={"job": job}))
    repo.upsert(specs)
    repo.observe(
        [StatusEntry(id=i, status="active", checked_at=NOW) for i in range(1, len(specs) + 1)]
    )
    rendered = {}
    candidate_service = CandidateService()
    with closing(RecommendationService(repo, resources=resources)) as service:
        for key, language, role, years, text in SYNTHETIC_CANDIDATES:
            analysis = candidate_service.analyze_resume(*resume(language, text), language=language)
            assert analysis.status == "ready", analysis.status
            prefs = SearchPreferences(
                selected_roles=(role,),
                accepted_detected_skills=analysis.extraction.detected_skills,
                filters=SearchFilters(max_results=len(specs)),
            )
            options = RecommendationOptions(mode="local", language=language, years_experience=years)
            result = service.recommend(analysis.profile, prefs, options)
            assert result.status == "success" and result.sync.attempts == 0, result.status
            assert len(result.recommendations) == len(specs)
            check_scores(result.recommendations)
            assessed, counts = gaps(result.recommendations)
            flow = Workflow(
                analysis=analysis, preferences=prefs, options=options, result=result, generated=NOW
            )
            rendered[key] = {
                "archive_rows_verified": verify_archive(flow, service, key),
                "models": result.model_ids,
                "assessable": assessed,
                "gaps": counts,
                "retrieval_only": sum(
                    i.evidence.ranking_basis == "retrieval_only" for i in result.recommendations
                ),
                "rows": [
                    i.model_dump(
                        mode="json",
                        include={
                            "title",
                            "identity",
                            "requirements",
                            "skills",
                            "role_evidence",
                            "seniority",
                            "rank",
                            "relative_score",
                            "quality",
                            "retrieval",
                            "components",
                            "evidence",
                        },
                    )
                    for i in result.recommendations
                ],
            }
    return rendered


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("extraction", "test", "e5"), default="extraction")
    parser.add_argument("--repeat", type=int, choices=range(4), default=3)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    cases = json.loads(FIXTURE.read_text(encoding="utf8"))
    with TemporaryDirectory(prefix="cm-task17f-") as root:
        directory = Path(root)
        os.environ["CAREERMATCH_DENIAL_LOG"] = str(directory / "network.log")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        sys.addaudithook(check_network)
        if options.mode == "extraction":
            result = interpret(cases, options.repeat)
        else:
            result = recommend(cases, directory, options.mode == "e5")
        assert not Path(os.environ["CAREERMATCH_DENIAL_LOG"]).exists()
    raw = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if options.output:
        options.output.write_text(raw, encoding="utf8")
    else:
        print(raw, end="")


if __name__ == "__main__":
    main()
