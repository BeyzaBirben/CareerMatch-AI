from collections import Counter
from time import perf_counter

from careermatch.evaluation.experiment import coverage
from careermatch.evaluation.reference import load
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.hybrid import HybridRanker, HybridRankingConfig, Weights
from careermatch.matching.hybrid.enhanced import EnhancedRanker
from careermatch.matching.persistence import DEFAULT_ARTIFACT_ROOT, load_baseline
from careermatch.planning import SearchPreferences
from careermatch.providers.selection import FilterOutcome
from careermatch.providers.service import assess_listing
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.services.pool import read_pool
from careermatch.services.resources import BASELINE_ID
from careermatch.storage.database import Database, load_config
from careermatch.storage.repository import JobRepository

from .reference import OUTPUT


def audit():
    repo = JobRepository(Database(load_config()))
    if not repo.db.path.is_file():
        return {"status": "no_local_database"}
    with repo.db.connection() as conn:
        if not all(
            repo.allowed(conn, "jobicy", action) for action in ("display", "process", "embeddings")
        ):
            return {"status": "permission_unavailable"}
    now = repo.now()
    filters = SearchFilters(country="Türkiye", remote_only=True)
    fresh = read_pool(repo, filters, 100, {})
    records = repo.list_jobs(100)
    retained = [
        r for r in records if (now - r.last_seen).total_seconds() <= 86400 * repo.db.config.job_days
    ]
    rows = [
        r for r in retained if assess_listing(r.listing, filters, now)[0] == FilterOutcome.MATCH
    ]
    jobs = (
        [e.stored.listing.job for e in fresh.entries]
        if fresh.entries
        else [r.listing.job for r in rows]
    )
    report = {
        "status": "fresh_active" if fresh.entries else "historical_text_only",
        "observed_at": now.isoformat(),
        "network_attempts": 0,
        "bounded_stored": len(records),
        "retained": len(retained),
        "fresh_active": fresh.summary.fresh_active,
        "eligible_fresh": fresh.summary.eligible,
        "compared": len(jobs),
        "selection": "fresh eligible budget 100, else latest 100 published retained "
        "records filtered for Türkiye remote",
    }
    if not jobs:
        return report
    baseline = load_baseline(DEFAULT_ARTIFACT_ROOT / (BASELINE_ID + ".json"))
    encoder = SemanticEncoder()
    chosen = load(OUTPUT / "development.json")["selection"]["weights"]
    profile = CandidateProfile(
        source_file_type="docx",
        clean_text="Built Python FastAPI services and PostgreSQL queries. Used Git and Docker.",
        confirmed_skills=["Python", "FastAPI", "SQL", "PostgreSQL", "Git", "Docker"],
        years_experience=2,
    )
    prefs = SearchPreferences(selected_roles=["Backend Developer"])
    ids = {j.identity: f"J{i + 1:03}" for i, j in enumerate(jobs)}
    for label, ranker in (
        ("legacy", HybridRanker(baseline, encoder)),
        (
            "enhanced",
            EnhancedRanker(baseline, encoder, HybridRankingConfig(weights=Weights(**chosen))),
        ),
    ):
        begin = perf_counter()
        index = ranker.build_index(jobs)
        ranked = ranker.rank(profile, index, preferences=prefs, top_k=len(jobs))
        report[label] = {
            "seconds": perf_counter() - begin,
            "top10": [ids[r.job.identity] for r in ranked[:10]],
            "top10_coverage": coverage(ranked[:10]),
            "pool_coverage": coverage(ranked),
            "categories": dict(Counter(u.category for r in ranked for u in r.requirements.units)),
            "all_ranked": len(ranked),
        }
    return report
