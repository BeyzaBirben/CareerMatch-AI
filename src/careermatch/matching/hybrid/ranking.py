from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter

from careermatch.contracts.titles import RoleEvidence
from careermatch.matching.embeddings import (
    SemanticEncoder,
    build_semantic_job_index,
    rank_semantic_job_index,
)
from careermatch.matching.embeddings.ranking import SemanticJobIndex
from careermatch.matching.hybrid.config import HybridRankingConfig, OrderingPolicy
from careermatch.matching.hybrid.evidence import CandidateEvidence, prepare_evidence
from careermatch.matching.hybrid.evidence_policy import assess_qualification_evidence, order_entries
from careermatch.matching.hybrid.explanations import SKILL_CODES, explain
from careermatch.matching.hybrid.fusion import fuse
from careermatch.matching.hybrid.interpretation_cache import (
    InterpretationCacheMetrics,
    JobInterpretationCache,
    job_cache_key,
    model_fingerprint,
)
from careermatch.matching.hybrid.models import (
    Components,
    EvidenceAssessment,
    HybridMatch,
    JobRequirements,
    Quality,
    RetrievalComponent,
    SkillMatch,
)
from careermatch.matching.hybrid.requirements import RequirementInterpreter
from careermatch.matching.hybrid.scoring import combine, match_experience, match_role, match_skills
from careermatch.matching.ranking import JobIndex, build_job_index, rank_job_index
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.planning import (
    CandidateSearchProfile,
    SearchPreferences,
    load_role_catalog,
)
from careermatch.planning.title_evidence import interpret_role, interpret_seniority
from careermatch.schemas import CandidateProfile, CanonicalJob, SearchFilters
from careermatch.skills import SkillExtractor


@dataclass(frozen=True, repr=False)
class PreparedJob:
    job: CanonicalJob
    requirements: JobRequirements
    role_evidence: RoleEvidence


@dataclass(frozen=True, repr=False)
class HybridIndex:
    lexical: JobIndex
    semantic: SemanticJobIndex
    jobs: tuple[PreparedJob, ...]


@dataclass(frozen=True, repr=False)
class Assessment:
    item: PreparedJob
    retrieval: RetrievalComponent
    skills: SkillMatch
    components: Components
    codes: tuple[str, ...]


def eligible(job: CanonicalJob, filters: SearchFilters, as_of: datetime) -> bool:
    for field in ("country", "city"):
        expected = getattr(filters, field)
        if expected and expected.casefold() != (getattr(job, field) or "").casefold():
            return False
    if filters.max_age_days is not None and (
        job.posted_at is None
        or not 0 <= (as_of - job.posted_at).total_seconds() <= filters.max_age_days * 86400
    ):
        return False
    return (
        (not filters.work_modes or job.work_mode in filters.work_modes)
        and (not filters.employment_types or job.employment_type in filters.employment_types)
        and (not filters.providers or job.source in filters.providers)
    )


class HybridRanker:
    def __init__(
        self,
        tfidf_baseline: TfidfBaseline,
        semantic_encoder: SemanticEncoder,
        config: HybridRankingConfig | None = None,
        *,
        interpretation_cache: JobInterpretationCache | None = None,
    ) -> None:
        if not isinstance(semantic_encoder, SemanticEncoder):
            raise ValueError("Hybrid ranking requires an available semantic encoder.")
        self.baseline = tfidf_baseline
        self.encoder = semantic_encoder
        self.config = HybridRankingConfig.model_validate(config or HybridRankingConfig())
        self.extractor = SkillExtractor()
        self.interpreter = RequirementInterpreter(self.extractor)
        self.catalog = load_role_catalog(taxonomy=self.extractor.taxonomy)
        self.interpretation_cache = interpretation_cache
        self._identity_signature: tuple | None = None
        self._identity_payload: dict[str, str] | None = None

    def _interpreter_identity(self) -> dict[str, str]:
        interpreter_version = getattr(
            self.interpreter,
            "version",
            "bilingual-1"
            if type(self.interpreter).__name__ == "RequirementInterpreter"
            else getattr(self, "version", "legacy"),
        )
        signature = (
            type(self),
            getattr(self, "version", "legacy"),
            type(self.interpreter),
            interpreter_version,
            type(self.extractor),
            self.extractor.taxonomy,
            self.catalog,
        )
        if self._identity_signature != signature or self._identity_payload is None:
            self._identity_payload = {
                "ranker_class": type(self).__name__,
                "profile_version": str(getattr(self, "version", "legacy")),
                "interpreter_class": type(self.interpreter).__name__,
                "interpreter_version": str(interpreter_version),
                "extractor_class": type(self.extractor).__name__,
                "taxonomy_sha256": model_fingerprint(self.extractor.taxonomy),
                "role_catalog_sha256": model_fingerprint(self.catalog),
            }
            self._identity_signature = signature
        return self._identity_payload

    def role_for(self, title: str) -> str | None:
        return self.interpret_job_role(title).role_id

    def interpret_job_role(self, title: str) -> RoleEvidence:
        return interpret_role(self.catalog, title)

    def evidence_input(self, candidate: CandidateProfile) -> CandidateProfile:
        return candidate

    def retrieval_input(self, candidate: CandidateProfile) -> CandidateProfile | str:
        return candidate

    def build_index(
        self,
        jobs: Sequence[CanonicalJob],
        *,
        timings: dict | None = None,
        seniority_labels: Mapping[str, str | None] | None = None,
        interpretation_metrics: InterpretationCacheMetrics | None = None,
    ) -> HybridIndex:
        if not isinstance(jobs, (list, tuple)) or len(jobs) > self.config.max_jobs:
            raise ValueError("Invalid hybrid job pool.")
        times = timings if timings is not None else {}
        start = perf_counter()
        lexical = build_job_index(self.baseline, jobs)
        times["lexical_index"] = perf_counter() - start
        start = perf_counter()
        semantic = build_semantic_job_index(self.encoder, lexical.jobs)
        times["semantic_index"] = perf_counter() - start
        start = perf_counter()
        prepared = []
        if self.interpretation_cache is not None:
            interpreter_id = self._interpreter_identity()
            metrics = (
                interpretation_metrics
                if interpretation_metrics is not None
                else InterpretationCacheMetrics(
                    cache_version=self.interpretation_cache.cache_version,
                    max_entries=self.interpretation_cache.max_entries,
                    max_bytes=self.interpretation_cache.max_bytes,
                )
            )
            for job in lexical.jobs:
                provider_seniority = (
                    seniority_labels.get(job.identity) if seniority_labels else None
                )
                key = job_cache_key(
                    job,
                    interpreter_id,
                    provider_seniority=provider_seniority,
                    cache_version=self.interpretation_cache.cache_version,
                )
                cached = self.interpretation_cache.get_or_compute(
                    key,
                    source=job.source,
                    source_state=job.source_state,
                    description_quality=job.description_quality,
                    compute=lambda j=job, ps=provider_seniority: (
                        self.interpreter.interpret(j),
                        self.interpret_job_role(j.title),
                        interpret_seniority(j.title, ps, j.employment_type),
                    ),
                    metrics=metrics,
                )
                prepared.append(PreparedJob(job, cached.requirements, cached.role_evidence))
            times["job_interpretation_cache_lookup"] = metrics.lookup_seconds
            times["job_interpretation_compute"] = metrics.interpretation_seconds
            times["job_interpretation"] = perf_counter() - start
        else:
            interpreted = {}
            titles = {}
            for job in lexical.jobs:
                key = (
                    job.description,
                    job.required_skills,
                    job.preferred_skills,
                    job.years_required,
                )
                if interpretation_metrics is not None:
                    interpretation_metrics.requested += 1
                    interpretation_metrics.misses += 1
                if key not in interpreted:
                    if interpretation_metrics is not None:
                        interpretation_metrics.interpreter_calls += 1
                    interpreted[key] = self.interpreter.interpret(job)
                if job.title not in titles:
                    titles[job.title] = self.interpret_job_role(job.title)
                prepared.append(PreparedJob(job, interpreted[key], titles[job.title]))
            elapsed = perf_counter() - start
            if interpretation_metrics is not None:
                interpretation_metrics.interpretation_seconds += elapsed
            times["job_interpretation_cache_lookup"] = 0.0
            times["job_interpretation_compute"] = elapsed
            times["job_interpretation"] = elapsed
        return HybridIndex(lexical, semantic, tuple(prepared))

    def assess(
        self,
        candidate: CandidateProfile,
        index: HybridIndex,
        preferences: SearchPreferences | CandidateSearchProfile | None = None,
        *,
        as_of: datetime | None = None,
        timings: dict | None = None,
    ) -> tuple[CandidateEvidence, list[Assessment]]:
        times = timings if timings is not None else {}
        start = perf_counter()
        candidate = CandidateProfile.model_validate(candidate)
        evidence = prepare_evidence(
            self.evidence_input(candidate), preferences, self.extractor, self.catalog
        )
        times["candidate_evidence"] = perf_counter() - start
        start = perf_counter()
        jobs = {item.job.identity: item.job for item in index.jobs}
        if (
            len(jobs) != len(index.jobs)
            or len(jobs) > self.config.max_jobs
            or any(
                len(pool) != len(jobs) or {job.identity: job for job in pool} != jobs
                for pool in (index.lexical.jobs, index.semantic.jobs)
            )
        ):
            raise ValueError("Incompatible hybrid indexes.")
        now = as_of or datetime.now(UTC)
        if now.utcoffset() is None:
            raise ValueError("Filter time must specify a timezone.")
        selected = {key for key, job in jobs.items() if eligible(job, evidence.filters, now)}
        if not selected:
            return evidence, []
        query = self.retrieval_input(candidate)
        left = rank_job_index(self.baseline, query, index.lexical, top_k=len(jobs))
        right = rank_semantic_job_index(
            self.encoder, query, index.semantic, top_k=len(jobs), timings=times
        )
        retrieval = fuse(
            [row for row in left if row.job_identity in selected],
            [row for row in right if row.job_identity in selected],
            self.config,
        )
        times["retrieval"] = perf_counter() - start
        start = perf_counter()
        assessments = []
        for item in index.jobs:
            if item.job.identity not in selected:
                continue
            channel = retrieval[item.job.identity]
            skills = match_skills(evidence, item.requirements, self.config)
            experience, exp_code = match_experience(evidence.years, item.requirements)
            role, role_code = match_role(
                evidence.roles, item.role_evidence.role_id, self.catalog, self.config.related
            )
            codes = [
                "HYBRID_RANKING",
                *channel.warnings,
                *item.requirements.warnings,
                *(code for field, code in SKILL_CODES.items() if getattr(skills, field)),
                exp_code,
                role_code,
            ]
            if item.job.description_quality == "missing":
                codes.append("TITLE_ONLY_JOB")
            if item.job.description_quality == "snippet":
                codes.append("SNIPPET_JOB")
            components = Components(
                retrieval=channel.score, skills=skills.score, experience=experience, role=role
            )
            assessments.append(Assessment(item, channel, skills, components, tuple(codes)))
        times["structured_matching"] = perf_counter() - start
        return evidence, assessments

    def rank(
        self,
        candidate: CandidateProfile,
        index: HybridIndex,
        *,
        top_k: int = 10,
        preferences: SearchPreferences | CandidateSearchProfile | None = None,
        as_of: datetime | None = None,
        timings: dict | None = None,
        ordering_policy: OrderingPolicy | None = None,
        ordering_parameters: dict[str, float] | None = None,
    ) -> tuple[HybridMatch, ...]:
        if type(top_k) is not int or not 1 <= top_k <= self.config.max_returned:
            raise ValueError("Invalid hybrid result limit.")
        times = timings if timings is not None else {}
        selected_policy = (
            self.config.ordering_policy if ordering_policy is None else ordering_policy
        )
        evidence, rows = self.assess(candidate, index, preferences, as_of=as_of, timings=times)
        start = perf_counter()
        scored = [(row, *combine(row.components, self.config)) for row in rows]
        times["hybrid_score"] = perf_counter() - start
        start = perf_counter()
        assessed_entries = []
        for row, score, coverage, effective in scored:
            assessment = EvidenceAssessment.assess(
                row.item.job.description_quality,
                row.skills,
                row.item.requirements.minimum_years,
                row.components,
                self.config.weights,
            )
            quality = Quality(
                configured_weights=self.config.weights,
                available_weight=coverage,
                effective_weights=effective,
                required_known=row.skills.required is not None,
                preferred_known=row.skills.preferred is not None,
                candidate_skill_evidence=bool(evidence.skills),
                candidate_years_known=evidence.years is not None,
                job_years_known=row.item.requirements.minimum_years is not None,
                role_preference_known=bool(evidence.roles),
            )
            qualification = assess_qualification_evidence(
                row.skills, row.item.requirements, row.components, quality
            )
            assessed_entries.append(
                (
                    (row, score, coverage, effective, assessment, quality, qualification),
                    row.item.job.identity,
                    score,
                    coverage,
                    assessment,
                    qualification,
                )
            )
        policy_start = perf_counter()
        ordered = order_entries(assessed_entries, selected_policy, ordering_parameters)
        times["ordering_policy"] = perf_counter() - policy_start
        times["sorting"] = perf_counter() - start
        start = perf_counter()
        results = []
        limit = (
            min(top_k, preferences.filters.max_results)
            if preferences and preferences.filters
            else top_k
        )
        for rank, ordered_item in enumerate(ordered[:limit], 1):
            row, score, coverage, effective, assessment, quality, qualification = (
                ordered_item.payload
            )
            codes = list(row.codes)
            if assessment.ranking_basis == "retrieval_only":
                codes.append("RETRIEVAL_ONLY_RANKING")
            codes.append(
                {
                    "positive_observed": "STRUCTURED_REQUIREMENT_EVIDENCE",
                    "insufficient_positive_evidence": "INSUFFICIENT_POSITIVE_EVIDENCE",
                    "not_assessable": "REQUIREMENTS_NOT_ASSESSABLE",
                }[assessment.requirement_evidence]
            )
            if coverage < 1.0 - 1e-12:
                codes.append("LOW_INFORMATION_COVERAGE")
                if self.config.missing_policy == "neutral_half" and score is not None:
                    codes.append("MISSING_NEUTRAL_IMPUTATION")
                elif self.config.missing_policy == "observed_weight" and score is not None:
                    codes.append("OBSERVED_WEIGHTS_ONLY")
            if score is None:
                codes.append("UNSCORABLE")
            explanation = explain(
                self.config.language, row.skills, tuple(codes), row.components, effective
            )
            results.append(
                HybridMatch(
                    job=row.item.job,
                    rank=rank,
                    final_score=score,
                    lexical_model_id=self.baseline.metadata.model_id,
                    semantic_model_id=self.encoder.model_id,
                    retrieval=row.retrieval,
                    requirements=row.item.requirements,
                    role_evidence=row.item.role_evidence,
                    skills=row.skills,
                    components=row.components,
                    quality=quality,
                    evidence_assessment=assessment,
                    qualification_evidence=qualification,
                    ordering_policy=ordered_item.policy,
                    ordering_policy_version=ordered_item.version,
                    ordering_policy_parameters=ordered_item.parameters,
                    ordering_score=ordered_item.ordering_score,
                    legacy_rank=ordered_item.legacy_rank,
                    ordering_reasons=ordered_item.reasons,
                    reason_codes=codes,
                    explanation=explanation,
                )
            )
        times["explanation_and_output"] = perf_counter() - start
        return tuple(results)
