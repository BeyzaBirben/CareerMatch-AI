import asyncio
import json
from io import BytesIO
from time import perf_counter

from check_jobicy import parser, settings, summarize
from docx import Document

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.config import MODEL_REVISION
from careermatch.matching.embeddings.exceptions import EmbeddingError
from careermatch.matching.embeddings.validation import offline_inference
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.planning import QueryPlanner, SearchPreferences
from careermatch.providers import JobDiscoveryService, ProviderRegistry, load_board_catalog
from careermatch.providers.jobicy.models import FeedDiscovery
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.skills import enrich_candidate_skills


def synthetic_candidate() -> CandidateProfile:
    document = Document()
    document.add_paragraph("Fictional backend developer")
    document.add_paragraph(
        "Built Python and FastAPI services. Wrote SQL queries and used PostgreSQL, Git and Docker."
    )
    output = BytesIO()
    document.save(output)
    profile = create_candidate_profile(parse_resume(output.getvalue(), "synthetic.docx"))
    return enrich_candidate_skills(
        CandidateProfile.model_validate(
            profile.model_dump(context={"include_sensitive": True}) | {"years_experience": 2},
        )
    )


def rank_active(
    candidate: CandidateProfile, preferences: SearchPreferences, result: FeedDiscovery
) -> dict:
    listings = result.active_listings
    if not listings:
        return {"status": "no_confirmed_active_eligible_jobs", "ranked_count": 0}
    timings = {}
    with offline_inference():
        start = perf_counter()
        corpus, _, _ = load_evaluation_fixtures()
        baseline = TfidfBaseline().fit(corpus)
        timings["tfidf_fit"] = perf_counter() - start
        start = perf_counter()
        encoder = SemanticEncoder()
        timings["e5_load"] = perf_counter() - start
        if not encoder.real_model or encoder.config.model_revision != MODEL_REVISION:
            raise ValueError("An approved local E5 model is required.")
        ranker = HybridRanker(baseline, encoder)
        index = ranker.build_index(tuple(row.job for row in listings), timings=timings)
        start = perf_counter()
        ranked = ranker.rank(candidate, index, top_k=5, preferences=preferences)
        timings["hybrid_rank"] = perf_counter() - start
    confirmed = {
        str(entry.id): entry for entry in result.availability.entries if entry.status == "active"
    }
    rows = []
    for match in ranked:
        job = match.job
        rows.append(
            {
                "rank": match.rank,
                "title": job.title,
                "employer": job.company,
                "provider": "Jobicy",
                "url": str(job.url),
                "posted_at": job.posted_at.isoformat() if job.posted_at else None,
                "geographic_assessment": result.geography[job.identity].model_dump(),
                "availability": confirmed[job.external_id].model_dump(mode="json"),
                "relative_score": match.final_score,
                "components": match.components.model_dump(),
                "raw_lexical": match.retrieval.lexical,
                "raw_semantic": match.retrieval.semantic,
                "normalized_semantic": match.retrieval.normalized_semantic,
                "matched_required": match.skills.matched_required,
                "required_not_evidenced": match.skills.missing_required,
                "preferred_not_evidenced": match.skills.missing_preferred,
                "job_minimum_experience": match.requirements.minimum_years,
                "available_weight": match.quality.available_weight,
                "evidence": match.evidence_assessment.model_dump(mode="json"),
                "explanation": match.explanation,
            }
        )
    return {
        "status": "ranked",
        "model_revision": MODEL_REVISION,
        "device": encoder.config.device,
        "ranked_count": len(listings),
        "top": rows,
        "seconds": timings,
    }


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    if not args.live or args.taxonomy or not 1 <= args.check_count <= 100:
        cli.error("Use --live and a status-check count from 1 to 100.")
    started = perf_counter()
    candidate = synthetic_candidate()
    preferences = SearchPreferences(
        selected_roles=["Backend Developer"],
        accepted_detected_skills=["Python", "FastAPI", "SQL"],
    )
    plan = QueryPlanner().plan(
        candidate,
        SearchPreferences(
            **preferences.model_dump(exclude={"filters"}),
            filters=SearchFilters(country="Türkiye", remote_only=True, max_results=100),
        ),
    )
    config, queries = settings(args)
    service = JobDiscoveryService(ProviderRegistry(load_board_catalog()))
    result = asyncio.run(
        service.fetch_jobicy(
            queries,
            config,
            plan=plan,
            check_count=args.check_count,
            live=True,
        )
    )
    report = summarize(result)
    try:
        report["matching"] = rank_active(candidate, preferences, result)
    except EmbeddingError as error:
        report["matching"] = {"status": "local_embedding_failed", "outcome": error.code.value}
    report["total_seconds"] = perf_counter() - started
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["matching"]["status"] == "ranked" else 1


if __name__ == "__main__":
    raise SystemExit(main())
