import argparse
import json
import math
import platform
import statistics
from io import BytesIO
from pathlib import Path
from time import perf_counter

from docx import Document

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.validation import _peak_working_set, offline_inference
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.hybrid.evaluation import OUTPUT, load_cases, save
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.planning import SearchPreferences
from careermatch.schemas import CanonicalJob
from careermatch.skills import enrich_candidate_skills


def run() -> dict:
    corpus, _, _ = load_evaluation_fixtures()
    start = perf_counter()
    baseline = TfidfBaseline().fit(corpus)
    fit = perf_counter() - start
    start = perf_counter()
    encoder = SemanticEncoder()
    load = perf_counter() - start
    if not encoder.real_model:
        raise ValueError("Benchmark requires local pretrained weights.")
    ranker = HybridRanker(baseline, encoder)
    doc = Document()
    private = "SYNTHETIC_PRIVATE_MARKER"
    doc.add_paragraph(private)
    doc.add_paragraph("Python ve FastAPI ile ödeme servisleri geliştirdim. PostgreSQL kullandım.")
    stream = BytesIO()
    doc.save(stream)
    candidate = enrich_candidate_skills(
        create_candidate_profile(parse_resume(stream.getvalue(), "synthetic.docx")),
        extractor=ranker.extractor,
    )
    prefs = SearchPreferences(
        selected_roles=["Backend Geliştirici"], accepted_detected_skills=["Python"]
    )
    templates = load_cases("development")[0].jobs
    report = {
        "model_revision": encoder.config.model_revision,
        "semantic_id": encoder.model_id,
        "tfidf_model_id": baseline.metadata.model_id,
        "dependencies": {**encoder.runtime_versions, **baseline.metadata.dependencies},
        "hardware": platform.processor(),
        "os": platform.system(),
        "python": platform.python_version(),
        "device": encoder.config.device,
        "threads": encoder.config.cpu_threads,
        "batch": encoder.config.batch_size,
        "tfidf_fit_ms": fit * 1000,
        "model_load_ms": load * 1000,
        "warmups": 2,
        "repetitions": 10,
        "top_k": 10,
        "pools": {},
    }
    for count in (100, 1000):
        jobs = [
            CanonicalJob(
                **{
                    **templates[i % len(templates)].model_dump(),
                    "external_id": f"bench-{count}-{i:04}",
                }
            )
            for i in range(count)
        ]
        setup = {}
        index = ranker.build_index(jobs, timings=setup)
        for _ in range(2):
            ranker.rank(candidate, index, preferences=prefs)
        measurements = []
        for _ in range(10):
            times = {}
            start = perf_counter()
            rows = ranker.rank(candidate, index, preferences=prefs, timings=times)
            times["end_to_end"] = perf_counter() - start
            measurements.append(times)
        serialized = json.dumps([r.to_ranked_job().model_dump(mode="json") for r in rows])
        if len(rows) != 10 or private in serialized or str(candidate.profile_id) in serialized:
            raise ValueError("Integration check failed.")
        summary = {}
        for stage in measurements[0]:
            values = sorted(r[stage] * 1000 for r in measurements)
            summary[stage] = {
                "median_ms": statistics.median(values),
                "p95_ms": values[math.ceil(len(values) * 0.95) - 1],
            }
        report["pools"][count] = {
            "setup_ms": {k: v * 1000 for k, v in setup.items()},
            "stages": summary,
            "peak_process_bytes": _peak_working_set(),
            "cache": encoder.cache.statistics(),
        }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Real offline DOCX integration and hybrid benchmark."
    )
    parser.add_argument("--output", type=Path, default=OUTPUT / "benchmark.json")
    args = parser.parse_args()
    with offline_inference():
        report = run()
        save(report, args.output)
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
