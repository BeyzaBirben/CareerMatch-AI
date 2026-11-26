import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime
from time import monotonic

import httpx

from careermatch.planning import JobSearchPlan
from careermatch.providers.adapters import (
    GreenhouseProvider,
    JobProvider,
    LeverProvider,
    unavailable,
)
from careermatch.providers.config import BoardCatalog, FetchLimits, ProviderName
from careermatch.providers.http import JOBICY_PACER, Budget, PublicHttp, RequestPacer
from careermatch.providers.jobicy.adapter import JobicyProvider, deduplicate_feed
from careermatch.providers.jobicy.config import (
    MAX_STATUS_IDS,
    FeedQuery,
    JobicyConfig,
    TaxonomyRequest,
)
from careermatch.providers.jobicy.eligibility import assess_geography
from careermatch.providers.jobicy.models import (
    AvailabilityResult,
    FeedDiscovery,
    FeedListing,
    GeographyAssessment,
)
from careermatch.providers.models import DiscoveryResult, Outcome
from careermatch.providers.selection import FilterOutcome, deduplicate, filter_job
from careermatch.schemas import SearchFilters


class ProviderRegistry:
    def __init__(
        self,
        catalog: BoardCatalog,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        implementations: Mapping[ProviderName, JobProvider] | None = None,
    ) -> None:
        self.catalog = BoardCatalog.model_validate(catalog)
        self.jobicy = JobicyProvider()
        self.providers: dict[ProviderName, JobProvider] = (
            dict(implementations)
            if implementations is not None
            else {"lever": LeverProvider(now=now), "greenhouse": GreenhouseProvider(now=now)}
        )
        if any(name != provider.capabilities.provider for name, provider in self.providers.items()):
            raise ValueError("Provider registry identifiers do not agree.")


class JobDiscoveryService:
    def __init__(
        self,
        registry: ProviderRegistry,
        *,
        limits: FetchLimits | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], float] = monotonic,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.registry = registry
        self.limits = FetchLimits.model_validate(limits if limits is not None else FetchLimits())
        self.transport = transport
        self.clock = clock
        self.sleeper = sleeper
        self.now = now
        self.jobicy_pacer = RequestPacer() if transport is not None else JOBICY_PACER

    def _verify_mode(self, live: bool) -> None:
        if type(live) is not bool or (self.transport is None and not live):
            raise ValueError("Explicit live opt-in is required.")
        if self.transport is not None and live:
            raise ValueError("Injected transports produce demo results.")

    @staticmethod
    def _filters(filters: SearchFilters | None, plan: JobSearchPlan | None) -> SearchFilters | None:
        if plan is not None:
            if filters is not None:
                raise ValueError("Provide a search plan or filters.")
            filters = SearchFilters.model_validate(plan.to_discovery_payload()["filters"])
        return SearchFilters.model_validate(filters) if filters is not None else None

    def _jobicy_http(self, config: JobicyConfig, live: bool) -> PublicHttp:
        self._verify_mode(live)
        if not config.enabled:
            raise ValueError("Jobicy is disabled.")
        return PublicHttp(
            Budget(config.limits, self.clock),
            transport=self.transport,
            sleeper=self.sleeper,
            now=self.now,
        )

    async def check_jobicy_statuses(
        self,
        ids: Sequence[int],
        config: JobicyConfig,
        *,
        live: bool = False,
    ) -> AvailabilityResult:
        config = JobicyConfig.model_validate(config)
        async with self._jobicy_http(config, live) as http:
            return await self.registry.jobicy.statuses(ids, http, self.jobicy_pacer)

    async def jobicy_taxonomy(
        self,
        request: TaxonomyRequest,
        config: JobicyConfig,
        *,
        live: bool = False,
    ) -> tuple[str, ...]:
        config = JobicyConfig.model_validate(config)
        async with self._jobicy_http(config, live) as http:
            return await self.registry.jobicy.taxonomy(request, http, self.jobicy_pacer)

    async def fetch_jobicy(
        self,
        queries: Sequence[FeedQuery],
        config: JobicyConfig,
        *,
        filters: SearchFilters | None = None,
        plan: JobSearchPlan | None = None,
        check_count: int = 0,
        status_selection: Callable[
            [tuple[FeedListing, ...], tuple[FeedListing, ...]], Sequence[int]
        ]
        | None = None,
        live: bool = False,
    ) -> FeedDiscovery:
        config = JobicyConfig.model_validate(config)
        if not isinstance(queries, (tuple, list)) or not 1 <= len(queries) <= config.max_queries:
            raise ValueError("Jobicy query budget exceeded.")
        selected = tuple(dict.fromkeys(FeedQuery.model_validate(query) for query in queries))
        if not 1 <= len(selected) <= config.max_queries or any(
            query.count > config.limits.page_size for query in selected
        ):
            raise ValueError("Jobicy query budget exceeded.")
        if type(check_count) is not int or not 0 <= check_count <= 100:
            raise ValueError("Invalid discovery status-check limit.")
        filters = self._filters(filters, plan)
        results = []
        rows = []
        normalization = 0.0
        start = self.clock()
        availability = None
        async with self._jobicy_http(config, live) as http:
            if not filters or not filters.providers or "jobicy" in filters.providers:
                for query in selected:
                    result, new_rows, duration = await self.registry.jobicy.fetch(
                        query,
                        http,
                        self.jobicy_pacer,
                    )
                    results.append(result)
                    rows.extend(new_rows)
                    normalization += duration
            phase = self.clock()
            listings, duplicates = deduplicate_feed(rows)
            dedup_seconds = self.clock() - phase
            phase = self.clock()
            eligible, geography, counts = select_feed(listings, filters, self.now())
            filter_seconds = self.clock() - phase
            if status_selection is not None or check_count:
                ids = (
                    status_selection(listings, tuple(rows))
                    if status_selection is not None
                    else [int(row.job.external_id) for row in eligible[:check_count]]
                )
                if len(ids) > MAX_STATUS_IDS:
                    raise ValueError("Discovery status selection exceeds the provider limit.")
                availability = await self.registry.jobicy.statuses(ids, http, self.jobicy_pacer)
        return FeedDiscovery(
            listings=listings,
            eligible=eligible,
            queries=tuple(results),
            geography=geography,
            duplicates=duplicates,
            rejected=counts["rejected"],
            unverifiable=counts["unverifiable"],
            filter_counts=counts,
            filters=filters,
            availability=availability,
            attempts=http.budget.attempts,
            paced_seconds=http.wait_seconds,
            normalization_seconds=normalization,
            dedup_seconds=dedup_seconds,
            filter_seconds=filter_seconds,
            elapsed_seconds=self.clock() - start,
        )

    async def fetch_boards(
        self,
        selected_boards: Sequence[str],
        *,
        filters: SearchFilters | None = None,
        plan: JobSearchPlan | None = None,
        live: bool = False,
    ) -> DiscoveryResult:
        self._verify_mode(live)
        if (
            not isinstance(selected_boards, (tuple, list))
            or len(selected_boards) > self.limits.max_boards
        ):
            raise ValueError("Invalid board selection or board limit exceeded.")
        if any(not isinstance(identifier, str) for identifier in selected_boards):
            raise ValueError("Invalid board identifier.")
        boards = tuple(self.registry.catalog.select(i) for i in dict.fromkeys(selected_boards))
        filters = self._filters(filters, plan)

        results = []
        budget = Budget(self.limits, self.clock)
        async with PublicHttp(
            budget, transport=self.transport, sleeper=self.sleeper, now=self.now
        ) as http:
            for board in boards:
                if filters and filters.providers and board.provider not in filters.providers:
                    outcome = unavailable(board, Outcome.PROVIDER_FILTERED)
                elif (provider := self.registry.providers.get(board.provider)) is None:
                    outcome = unavailable(board, Outcome.UNSUPPORTED)
                else:
                    outcome = await provider.fetch_board(board, http)
                results.append(outcome)

        jobs, duplicates = deduplicate(job for result in results for job in result.jobs)
        rejected = unverifiable = limit_exclusions = 0
        if filters is not None:
            current = self.now()
            accepted = []
            for job in jobs:
                state = filter_job(job, filters, current)
                if state == FilterOutcome.MATCH:
                    accepted.append(job)
                elif state == FilterOutcome.REJECTED:
                    rejected += 1
                else:
                    unverifiable += 1
            limit_exclusions = max(0, len(accepted) - filters.max_results)
            jobs = tuple(accepted[: filters.max_results])
        return DiscoveryResult(
            jobs=jobs,
            boards=tuple(results),
            duplicates=duplicates + sum(r.stats.duplicates for r in results),
            rejected=rejected,
            unverifiable=unverifiable,
            result_limit_exclusions=limit_exclusions,
            filters=filters,
        )


def assess_listing(
    row: FeedListing, filters: SearchFilters, now: datetime
) -> tuple[FilterOutcome, GeographyAssessment | None]:
    assessment = assess_geography(row, filters.country) if filters.country else None
    geography = (
        {
            "compatible": FilterOutcome.MATCH,
            "incompatible": FilterOutcome.REJECTED,
            "unknown": FilterOutcome.UNVERIFIABLE,
        }[assessment.status]
        if assessment
        else None
    )
    state = filter_job(
        row.job,
        filters,
        now,
        geography=geography,
        employment_options=(
            row.metadata.employment_types
            if len(row.metadata.employment_types) == len(row.metadata.employment_labels)
            else ()
        ),
    )
    return state, assessment


def select_feed(
    listings: tuple[FeedListing, ...],
    filters: SearchFilters | None,
    now: datetime,
) -> tuple[tuple[FeedListing, ...], dict[str, GeographyAssessment], dict[str, int]]:
    geography: dict[str, GeographyAssessment] = {}
    counts = {"rejected": 0, "unverifiable": 0, "result_limit": 0}
    accepted = []
    for row in listings:
        if filters:
            state, assessment = assess_listing(row, filters, now)
            if assessment:
                geography[row.job.identity] = assessment
            if state != FilterOutcome.MATCH:
                counts[state.value] += 1
                continue
        accepted.append(row)
    published = datetime.min.replace(tzinfo=UTC)
    accepted.sort(
        key=lambda row: (row.job.posted_at or published, int(row.job.external_id)), reverse=True
    )
    if filters:
        counts["result_limit"] = max(0, len(accepted) - filters.max_results)
        accepted = accepted[: filters.max_results]
    return tuple(accepted), geography, counts
