import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextvars import Context
from dataclasses import fields
from time import perf_counter

from careermatch.matching.embeddings.exceptions import EmbeddingError
from careermatch.matching.exceptions import MatchingError
from careermatch.matching.hybrid.evidence_policy import enrich_qualification_seniority
from careermatch.matching.hybrid.interpretation_cache import InterpretationCacheMetrics
from careermatch.matching.hybrid.models import HybridMatch
from careermatch.planning import QueryPlanner, SearchPreferences
from careermatch.providers import JobDiscoveryService, ProviderRegistry, load_board_catalog
from careermatch.providers.jobicy.config import load_jobicy_config
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.services.models import (
    Language,
    PoolSummary,
    RecommendationConfig,
    RecommendationItem,
    RecommendationOptions,
    RecommendationResult,
)
from careermatch.services.pool import Entry, read_pool
from careermatch.services.resources import ModelResources
from careermatch.storage.database import Database, StorageError, load_config
from careermatch.storage.embedding_cache import CacheMetrics
from careermatch.storage.repository import JobRepository
from careermatch.storage.sync import SyncCoordinator, SyncReport

MESSAGES = {
    "success": ("Recommendations ready.", "Öneriler hazır."),
    "partial_success": (
        "Fresh local jobs are available despite sync errors.",
        "Eşitleme hatasına rağmen güncel yerel ilanlar kullanılabildi.",
    ),
    "invalid_preferences": (
        "Review your preferences and result limit.",
        "Tercihleri ve sonuç sınırını gözden geçirin.",
    ),
    "role_selection_required": ("Select a target role.", "Hedef rolü seçin."),
    "empty_local_pool": (
        "Local pool is empty. Authorize synchronization to fetch public jobs.",
        "Yerel havuz boş. İlan almak için eşitlemeye izin verin.",
    ),
    "no_fresh_active_jobs": (
        "No recently verified active jobs.",
        "Yakın zamanda açık olduğu doğrulanmış ilan yok.",
    ),
    "no_geographically_eligible_jobs": (
        "No verified geographic matches.",
        "Coğrafi uyumu doğrulanmış ilan yok.",
    ),
    "no_jobs_matching_filters": (
        "No fresh jobs meet these filters.",
        "Bu filtrelere uyan güncel ilan yok.",
    ),
    "storage_unavailable": (
        "Check storage initialization and availability.",
        "Veritabanı kurulumunu ve erişimini kontrol edin.",
    ),
    "pool_changed": (
        "The eligible jobs changed during ranking. Retry the request.",
        "Sıralama sırasında ilan havuzu değişti. İsteği yineleyin.",
    ),
    "model_unavailable": (
        "Check local model setup in docs/SETUP.md.",
        "Yerel model kurulumunu docs/SETUP.md belgesinden kontrol edin.",
    ),
    "ranking_failed": ("Unable to complete local ranking.", "Yerel sıralama tamamlanamadı."),
    "resource_limit": ("Local inference limit reached.", "Yerel çıkarım sınırına ulaşıldı."),
    "internal_error": ("Recommendation unavailable.", "Öneri işlemi tamamlanamadı."),
}


def present(match: HybridMatch, entry: Entry, language: Language) -> RecommendationItem:
    job = entry.stored.listing.job
    freshness = entry.stored.freshness
    qualification = enrich_qualification_seniority(match.qualification_evidence, entry.seniority)
    if match.evidence_assessment.ranking_basis == "retrieval_only":
        limitation = (
            "Metin benzerliği adayın ilan şartlarını karşıladığını göstermez."
            if language == "tr"
            else "Text relevance does not establish qualification compatibility."
        )
    elif qualification is not None and qualification.tier == "text_and_role_only":
        limitation = (
            "Metin ve rol uyumu adayın ilan şartlarını karşıladığını göstermez."
            if language == "tr"
            else "Text and role relevance does not establish qualification compatibility."
        )
    else:
        limitation = None
    return RecommendationItem(
        rank=match.rank,
        identity=job.identity,
        title=job.title,
        employer=job.company,
        provider=job.source,
        source_state=job.source_state,
        url=str(job.url),
        published=job.posted_at,
        work_mode=job.work_mode,
        employment_type=job.employment_type,
        location=job.location_text,
        metadata=entry.stored.listing.metadata,
        geography=entry.geography,
        role_evidence=match.role_evidence,
        seniority=entry.seniority,
        seniority_compatibility=entry.seniority_compatibility,
        checked_at=freshness.checked,
        fresh_until=freshness.deadline,
        relative_score=match.final_score,
        retrieval=match.retrieval,
        components=match.components,
        quality=match.quality,
        skills=match.skills,
        requirements=match.requirements,
        evidence=match.evidence_assessment,
        qualification_evidence=qualification,
        ordering_policy=match.ordering_policy,
        ordering_policy_version=match.ordering_policy_version,
        ordering_policy_parameters=match.ordering_policy_parameters,
        ordering_score=match.ordering_score,
        legacy_rank=match.legacy_rank,
        ordering_reasons=match.ordering_reasons,
        reason_codes=match.reason_codes,
        explanation=match.explanation,
        evidence_limitation=limitation,
    )


class RecommendationService:
    def __init__(
        self,
        repo: JobRepository | None = None,
        *,
        config: RecommendationConfig | None = None,
        resources: ModelResources | None = None,
        discovery: JobDiscoveryService | None = None,
    ) -> None:
        self.repo = repo if repo is not None else JobRepository(Database(load_config()))
        self.config = RecommendationConfig.model_validate(config or RecommendationConfig.load())
        self.resources = resources or ModelResources(self.repo)
        if self.resources.cache.repo is not self.repo:
            raise ValueError("Resources must use the same repository.")
        if self.resources.profile == "legacy":
            self.planner = QueryPlanner()
        else:
            from careermatch.matching.hybrid.enhanced import catalogs

            taxonomy, catalog = catalogs(self.resources.profile)
            self.planner = QueryPlanner(taxonomy=taxonomy, role_catalog=catalog)
        self.discovery = discovery
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="recommendations")

    def initialize_storage(self) -> None:
        self.repo.db.initialize()

    def close(self) -> None:
        self.worker.shutdown(wait=True, cancel_futures=True)
        self.resources.reset()

    def recommend(
        self,
        profile: CandidateProfile,
        preferences: SearchPreferences,
        options: RecommendationOptions | None = None,
    ) -> RecommendationResult:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.recommend_async(profile, preferences, options))
        raise RuntimeError("Use await recommend_async() in a running event loop.")

    async def _sync(self, times: dict[str, float]) -> SyncReport:
        start = perf_counter()
        coordinator = SyncCoordinator(self.repo)
        state = coordinator.due()
        times["synchronization_due_check"] = perf_counter() - start
        if state != "due":
            return SyncReport(state)
        live = self.repo.db.config.mode == "live"
        discovery = self.discovery
        if discovery is None:
            if not live:
                return SyncReport("permission_denied")
            discovery = JobDiscoveryService(ProviderRegistry(load_board_catalog()))
        return await coordinator.run(discovery, load_jobicy_config(), live=live)

    async def recommend_async(
        self,
        profile: CandidateProfile,
        preferences: SearchPreferences,
        options: RecommendationOptions | None = None,
    ) -> RecommendationResult:
        start = perf_counter()
        times = {}
        counts = dict.fromkeys(
            (
                "tfidf_initializations",
                "tfidf_fits",
                "encoder_initializations",
                "e5_initializations",
                "index_builds",
                "index_reuses",
                "candidate_encodings",
            ),
            0,
        )
        ids = {}
        sync = SyncReport("local_only")
        cache = CacheMetrics()
        interp_cache = InterpretationCacheMetrics(
            cache_version=self.resources.interpretation_cache.cache_version,
            max_entries=self.resources.interpretation_cache.max_entries,
            max_bytes=self.resources.interpretation_cache.max_bytes,
        )
        summary = PoolSummary()
        plan = None
        language = "en"
        warnings = []

        def finish(status, items=()):
            return RecommendationResult(
                status=status,
                message=MESSAGES[status][language == "tr"],
                source_mode=self.repo.db.config.mode,
                sync=sync,
                pool=summary,
                plan=plan,
                recommendations=items,
                counts=counts,
                cache=cache,
                interpretation_cache=interp_cache,
                model_ids=ids,
                seconds=times | {"recommendation_total": perf_counter() - start},
                warnings=tuple(warnings),
            )

        try:
            options = RecommendationOptions.model_validate({} if options is None else options)
            language = options.language
            profile = CandidateProfile.model_validate(profile)
            preferences = SearchPreferences.model_validate(preferences)
            if options.years_experience is not None:
                profile = profile.model_copy(update={"years_experience": options.years_experience})
            filters = preferences.filters or SearchFilters()
            requested = options.top_k
            if requested is None:
                requested = (
                    min(filters.max_results, 50)
                    if preferences.filters is not None
                    else self.config.default_top_k
                )
            preferences = preferences.model_copy(
                update={"filters": filters.model_copy(update={"max_results": requested})}
            )
            prepared = self.planner.prepare(profile, preferences)
            plan = self.planner.build(prepared)
            times["planning"] = perf_counter() - start
            if plan.status != "ready":
                return finish("role_selection_required")
        except (ValueError, TypeError):
            return finish("invalid_preferences")

        try:
            step = perf_counter()
            if options.mode == "live_if_due":
                try:
                    sync = await self._sync(times)
                except StorageError:
                    raise
                except Exception:
                    sync = SyncReport("failed", errors=("provider_error",))
            times["synchronization"] = perf_counter() - step
            if sync.outcome not in ("local_only", "complete", "empty"):
                warnings.append("SYNC_" + sync.outcome.upper())
            loop = asyncio.get_running_loop()
            summary, items, status = await loop.run_in_executor(
                self.worker,
                Context().run,
                self._rank,
                profile,
                prepared,
                requested,
                language,
                options.ordering_policy,
                counts,
                times,
                cache,
                interp_cache,
                ids,
                warnings,
            )
            if status == "success" and sync.outcome in (
                "partial",
                "failed",
                "rate_limited",
                "interrupted",
                "permission_denied",
            ):
                status = "partial_success"
            return finish(status, items)
        except StorageError:
            return finish("storage_unavailable")
        except Exception:
            return finish("internal_error")

    def _purge_revoked_cache(self, interp_cache: InterpretationCacheMetrics) -> None:
        cached_providers = self.resources.interpretation_cache.providers()
        if not cached_providers:
            return
        with self.repo.db.connection() as conn:
            for provider in cached_providers:
                if not all(
                    self.repo.allowed(conn, provider, op) for op in ("process", "display")
                ):
                    removed = self.resources.interpretation_cache.invalidate_source(
                        provider, reason="permission_revoked"
                    )
                    if removed:
                        interp_cache.invalidations += removed
                        if "permission_revoked" not in interp_cache.invalidation_reasons:
                            interp_cache.invalidation_reasons += ("permission_revoked",)

    def _rank(
        self,
        profile,
        prepared,
        requested,
        language,
        ordering_policy,
        counts,
        times,
        cache,
        interp_cache,
        ids,
        warnings,
    ):
        self._purge_revoked_cache(interp_cache)
        filters = prepared.filters
        pool = read_pool(self.repo, filters, self.config.pool_budget, times)
        summary = pool.summary
        if not pool.entries:
            status = "no_jobs_matching_filters"
            if not summary.stored:
                status = "empty_local_pool"
            elif not summary.fresh_active:
                status = "no_fresh_active_jobs"
            elif filters.country and not summary.compatible:
                status = "no_geographically_eligible_jobs"
            return summary, (), status
        if summary.omitted:
            warnings.append("RANKING_POOL_TRUNCATED")
        if summary.selected < requested:
            warnings.append("FEWER_ELIGIBLE_JOBS_THAN_REQUESTED")
        approved = prepared.model_copy(update={"filters": SearchFilters(max_results=requested)})
        with self.resources.lock:
            try:
                ranker = self.resources.ranker(language, counts, times, ids)
            except MatchingError as exc:
                warnings.append(exc.code.value)
                return summary, (), "model_unavailable"
            except (ValueError, OSError, RuntimeError):
                return summary, (), "model_unavailable"
            jobs = tuple(entry.stored.listing.job for entry in pool.entries)
            seniority_labels = {
                entry.identity: entry.stored.listing.metadata.seniority
                for entry in pool.entries
            }
            try:
                counts["index_builds"] += 1
                index = ranker.build_index(
                    jobs,
                    timings=times,
                    seniority_labels=seniority_labels,
                    interpretation_metrics=interp_cache,
                )
                start = perf_counter()
                ranked = ranker.rank(
                    profile,
                    index,
                    top_k=requested,
                    preferences=approved,
                    as_of=self.repo.now(),
                    timings=times,
                    ordering_policy=ordering_policy,
                )
                times["hybrid_rank"] = perf_counter() - start
            except StorageError:
                latest = read_pool(self.repo, filters, self.config.pool_budget, {})
                if pool.versions != latest.versions:
                    self._purge_revoked_cache(interp_cache)
                    return latest.summary, (), "pool_changed"
                raise
            except (EmbeddingError, MatchingError) as exc:
                warnings.append(exc.code.value)
                status = "resource_limit" if "LIMIT" in exc.code.value else "ranking_failed"
                return summary, (), status
            finally:
                counts["candidate_encodings"] = int("candidate_encoding" in times)
                metrics = self.resources.cache.metrics
                if metrics is not None:
                    for field in fields(metrics):
                        setattr(cache, field.name, getattr(metrics, field.name))
        step = perf_counter()
        latest = read_pool(self.repo, filters, self.config.pool_budget, {})
        times["final_validation"] = perf_counter() - step
        if pool.versions != latest.versions:
            self._purge_revoked_cache(interp_cache)
            return latest.summary, (), "pool_changed"
        entries = {entry.identity: entry for entry in latest.entries}
        return (
            latest.summary,
            tuple(present(m, entries[m.job_identity], language) for m in ranked),
            "success",
        )
