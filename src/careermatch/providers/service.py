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
from careermatch.providers.http import Budget, PublicHttp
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

    async def fetch_boards(
        self,
        selected_boards: Sequence[str],
        *,
        filters: SearchFilters | None = None,
        plan: JobSearchPlan | None = None,
        live: bool = False,
    ) -> DiscoveryResult:
        if type(live) is not bool or (self.transport is None and not live):
            raise ValueError("Explicit live opt-in is required.")
        if self.transport is not None and live:
            raise ValueError("Injected transports produce demo results.")
        if (
            not isinstance(selected_boards, (tuple, list))
            or len(selected_boards) > self.limits.max_boards
        ):
            raise ValueError("Invalid board selection or board limit exceeded.")
        if any(not isinstance(identifier, str) for identifier in selected_boards):
            raise ValueError("Invalid board identifier.")
        boards = tuple(self.registry.catalog.select(i) for i in dict.fromkeys(selected_boards))
        if plan is not None:
            if filters is not None:
                raise ValueError("Provide a search plan or filters.")
            filters = SearchFilters.model_validate(plan.to_discovery_payload()["filters"])
        if filters is not None:
            filters = SearchFilters.model_validate(filters)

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
