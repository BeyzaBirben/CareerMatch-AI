import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager
from zipfile import ZipFile

from careermatch.evaluation import operational as op
from careermatch.evaluation.annotations import validate_annotations
from careermatch.evaluation.experiment import configured, coverage, evaluate, guardrails
from careermatch.evaluation.freeze import COMPARISON, REFERENCE_DIGEST, original, state
from careermatch.evaluation.holdout import publish
from careermatch.evaluation.protocol import dataset, digest
from careermatch.evaluation.reference import FIXTURES, OUTPUT, ROOT, job, load
from careermatch.matching.embeddings.validation import offline_inference
from careermatch.matching.hybrid.enhanced import VERSION, EnhancedRanker, catalogs
from careermatch.matching.hybrid.evidence import CandidateEvidence
from careermatch.matching.hybrid.models import (
    Components,
    EvidenceAssessment,
    JobRequirements,
    Requirement,
)
from careermatch.matching.hybrid.revised import VERSION as REVISED
from careermatch.matching.hybrid.revised import RevisedExtractor, RevisedInterpreter, RevisedRanker
from careermatch.matching.hybrid.scoring import combine, match_skills


def verify_archive():
    old = original()
    with ZipFile(OUTPUT / "original-1.1.0-source.zip") as archive:
        for name, value in old["state"]["files"].items():
            if hashlib.sha256(archive.read(name).replace(b"\r\n", b"\n")).hexdigest() != value:
                raise ValueError("Original source snapshot mismatch")
    if digest(OUTPUT / "development.json") != old["development_report_sha256"]:
        raise ValueError("Original development report mismatch")
    return REFERENCE_DIGEST


def inputs():
    return dataset(FIXTURES / "development.json", "development"), validate_annotations(
        load(FIXTURES / "annotations.json"), "development", REVISED
    )


def diagnostics():
    i = RevisedInterpreter(RevisedExtractor(catalogs(REVISED)[0]))
    cases = load(FIXTURES / "diagnostics-1.2.json")
    output = {}
    for c in cases["requirements"]:
        actual = [[u.category, *u.skills] for u in i.interpret(job(c["text"])).units]
        output[c["id"]] = {"actual": actual, "pass": actual == c["expected"]}
    for c in cases["experience"]:
        obs = i.experience(c["text"], i.extractor)
        output[c["id"]] = {
            "kind": obs.kind,
            "minimum": obs.minimum,
            "pass": (obs.kind, obs.minimum) == (c["kind"], c["minimum"]),
        }
    return output


def evidence_contrast(weights):
    config = configured(weights)
    result = {}
    for name, category, skill in (
        ("missing", None, None),
        ("required_unmatched", "required", "Java"),
        ("preferred_unmatched", "preferred", "Java"),
        ("required_positive", "required", "Python"),
        ("preferred_positive", "preferred", "Python"),
    ):
        units = (
            [Requirement(category=category, skills=(skill,), source="structured")] if skill else []
        )
        req = JobRequirements(
            units=units, unknown=[], minimum_years=None, experience_scope="uncertain", warnings=[]
        )
        evidence = CandidateEvidence(
            skills={"Python": "user_confirmed"}, years=None, roles=(), filters=op.SearchFilters()
        )
        match = match_skills(evidence, req, config)
        components = Components(retrieval=0.8, skills=match.score, role=None, experience=None)
        score, weight, _ = combine(components, config)
        e = EvidenceAssessment.assess("full", match, None, components, config.weights)
        result[name] = dict(
            skills=match.score,
            score=score,
            available=weight,
            basis=e.ranking_basis,
            evidence=e.requirement_evidence,
        )
    return result


def compare():
    verify_archive()
    old = original()
    data, labels = inputs()
    before = state()
    profiles = {}
    historical = load(OUTPUT / "development.json")
    with offline_inference():
        for version in (VERSION, REVISED):
            run = evaluate(data, labels, dict(old, profile=version), comparison=True)
            if run["models"]["D_legacy"] != historical["models"]["D_legacy"]:
                raise ValueError("Legacy reproduction mismatch")
            if version == VERSION and run["models"]["weights_0"] != old["development_metrics"]:
                raise ValueError("Original experimental reproduction mismatch")
            for name, key, method in (
                ("legacy", "legacy", "D_legacy"),
                (version, "enhanced", "weights_0"),
            ):
                profiles[name] = dict(
                    ranking=run["models"][method],
                    extraction=run["extraction"][key],
                    coverage=run["coverage_top10"][key],
                    stability=run["stability"][key],
                    language={d: m[method] for d, m in run["language"].items()},
                )
    p = load(ROOT / "configs/quality_protocol.json")
    checks = guardrails(run, p)
    new, prior = (profiles[k]["ranking"] for k in (REVISED, VERSION))
    checks.update(
        recall=new["r10"] >= profiles["legacy"]["ranking"]["r10"] - p["recall_margin"],
        gain_over_legacy=new["ndcg5"] > profiles["legacy"]["ranking"]["ndcg5"] + p["tie_margin"],
        retained_quality=new["ndcg5"] >= prior["ndcg5"] - p["tie_margin"],
    )
    selected = REVISED if all(checks.values()) else VERSION
    out = dict(
        profiles=profiles,
        guardrails=checks,
        selected=selected,
        state=before,
        diagnostics=diagnostics(),
        preferred_contrast=evidence_contrast(old["selected_weights"]),
        pairs=run["pairs"],
    )
    if state() != before:
        raise ValueError("Study changed during evaluation")
    publish(COMPARISON, (json.dumps(out, indent=2, allow_nan=False) + "\n").encode(), lambda: None)
    return selected


class ReadOnlyDatabase(op.Database):
    @contextmanager
    def connection(self, **kwargs):
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only=ON")
            self.verify(conn)
            yield conn


def operational():
    repo = op.JobRepository(ReadOnlyDatabase(op.load_config()))
    with repo.db.connection() as conn:
        if not all(repo.allowed(conn, "jobicy", a) for a in ("display", "process", "embeddings")):
            raise ValueError("Unavailable permissions")
    now = repo.now()
    rows = repo.list_jobs(100)
    kept = [
        r for r in rows if (now - r.last_seen).total_seconds() <= 86400 * repo.db.config.job_days
    ]
    filters = op.SearchFilters(country="Türkiye", remote_only=True)
    jobs = [
        r.listing.job
        for r in kept
        if op.assess_listing(r.listing, filters, now)[0] == op.FilterOutcome.MATCH
    ]
    ids = {j.identity: f"J{i:03}" for i, j in enumerate(jobs, 1)}
    report = dict(
        population="historical_text_only",
        observed_at=now.isoformat(),
        stored=len(rows),
        retained=len(kept),
        jobs=len(jobs),
        fresh=sum(r.freshness.fresh_active for r in kept),
    )
    profile = op.CandidateProfile(
        source_file_type="docx",
        clean_text="Built Python FastAPI services and PostgreSQL queries. Used Git and Docker.",
        confirmed_skills=["Python", "FastAPI", "SQL", "PostgreSQL", "Git", "Docker"],
        years_experience=2,
    )
    if jobs:
        with offline_inference():
            baseline = op.load_baseline(op.DEFAULT_ARTIFACT_ROOT / (op.BASELINE_ID + ".json"))
            encoder = op.SemanticEncoder()
            scored_units = {}
            for version, cls in ((VERSION, EnhancedRanker), (REVISED, RevisedRanker)):
                ranker = cls(baseline, encoder, configured(original()["selected_weights"]))
                result = ranker.rank(
                    profile,
                    ranker.build_index(jobs),
                    preferences=op.SearchPreferences(selected_roles=["Backend Developer"]),
                    top_k=len(jobs),
                )
                scored_units[version] = {
                    (ids[r.job.identity], u.category, tuple(u.skills))
                    for r in result
                    for u in r.requirements.units
                    if u.category in ("required", "preferred")
                }
                report[version] = dict(
                    mentions=sum(
                        len(ranker.extractor.extract(j.description).mentions) for j in jobs
                    ),
                    groups=dict(Counter(u.category for r in result for u in r.requirements.units)),
                    pool=coverage(result),
                    top10=coverage(result[:10]),
                    order=[ids[r.job.identity] for r in result],
                )
            report["added_groups_by_category"] = dict(
                Counter(u[1] for u in scored_units[REVISED] - scored_units[VERSION])
            )
            report["removed_groups_by_category"] = dict(
                Counter(u[1] for u in scored_units[VERSION] - scored_units[REVISED])
            )
    publish(
        OUTPUT / "historical-15b1.json",
        (json.dumps(report, indent=2) + "\n").encode(),
        lambda: None,
    )
    return report["jobs"]
