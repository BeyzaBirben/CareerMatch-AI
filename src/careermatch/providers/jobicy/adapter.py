from collections import defaultdict
from collections.abc import Sequence
from typing import Annotated

from pydantic import Field, TypeAdapter, ValidationError

from careermatch.providers.adapters import status_code
from careermatch.providers.http import PublicHttp, RequestPacer
from careermatch.providers.jobicy.config import (
    MAX_STATUS_IDS,
    STATUS_BATCH_SIZE,
    FeedQuery,
    FeedRequest,
    JobId,
    StatusRequest,
    TaxonomyRequest,
)
from careermatch.providers.jobicy.models import (
    AvailabilityResult,
    FeedListing,
    FeedPage,
    QueryResult,
    StatusEntry,
    StatusPage,
)
from careermatch.providers.jobicy.normalizer import normalize_jobicy
from careermatch.providers.models import FetchStats, Outcome, ProviderFailure
from careermatch.providers.normalization import timestamp
from careermatch.providers.selection import deduplicate, key
from careermatch.schemas import ProviderStatus, SourceState

IDS = TypeAdapter(Annotated[list[JobId], Field(max_length=MAX_STATUS_IDS)])


class JobicyProvider:
    identifier = "jobicy"

    async def fetch(
        self,
        query: FeedQuery,
        http: PublicHttp,
        pacer: RequestPacer,
    ) -> tuple[QueryResult, list[FeedListing], float]:
        budget = http.budget
        start, attempts = budget.clock(), budget.attempts
        fetched_at = api_version = cursor = None
        seen_cursors: set[str] = set()
        seen_pages: set[frozenset[int]] = set()
        warnings: set[str] = set()
        rows: list[FeedListing] = []
        pages = raw = invalid = processed = 0
        normalization = 0.0
        outcome = Outcome.COMPLETE
        http.last_status = None
        state = SourceState.DEMO if http.synthetic else SourceState.LIVE
        try:
            for _ in range(budget.limits.max_pages):
                capacity = min(
                    budget.limits.max_records - budget.records,
                    budget.limits.max_board_records - processed,
                )
                if capacity <= 0:
                    raise ProviderFailure(Outcome.RECORD_LIMIT)
                data = await http.get_jobicy(FeedRequest(query=query, cursor=cursor), pacer)
                page = FeedPage.model_validate(data)
                echo = page.appliedFilters
                if (
                    page.jobCount > query.count
                    or echo.count != query.count
                    or (echo.geo, echo.industry, echo.cursor) != (query.geo, query.industry, cursor)
                    or echo.tag is not None
                ):
                    raise ProviderFailure(Outcome.INVALID_RESPONSE)
                fetched_at = http.now()
                api_version = page.apiVersion
                pages += 1
                raw += page.jobCount
                identities = frozenset(
                    row["id"]
                    for row in page.jobs
                    if isinstance(row, dict)
                    and type(row.get("id")) is int
                    and 0 < row["id"] <= 9007199254740991
                )
                if identities and identities in seen_pages:
                    raise ProviderFailure(Outcome.REPEATED_PAGE)
                seen_pages.add(identities)
                normalize_started = budget.clock()
                try:
                    for record in page.jobs[:capacity]:
                        budget.remaining_time()
                        processed += 1
                        budget.records += 1
                        try:
                            row = normalize_jobicy(
                                record,
                                query,
                                fetched_at,
                                state,
                                budget.limits.max_description_chars,
                            )
                        except (ValueError, TypeError):
                            invalid += 1
                        else:
                            rows.append(row)
                            warnings.update(row.warnings)
                finally:
                    normalization += budget.clock() - normalize_started
                budget.remaining_time()
                if page.jobCount > capacity:
                    raise ProviderFailure(Outcome.RECORD_LIMIT)
                if page.nextCursor is None:
                    break
                if page.nextCursor in seen_cursors:
                    raise ProviderFailure(Outcome.REPEATED_CURSOR)
                seen_cursors.add(page.nextCursor)
                cursor = page.nextCursor
            else:
                outcome = Outcome.PAGE_LIMIT
        except ValidationError:
            outcome = Outcome.INVALID_RESPONSE
        except ProviderFailure as failure:
            outcome = failure.outcome
        if invalid:
            warnings.add("INVALID_RECORDS")
            if outcome == Outcome.COMPLETE:
                outcome = Outcome.INVALID_RECORDS
        if outcome == Outcome.COMPLETE and not rows:
            outcome = Outcome.EMPTY
        return (
            QueryResult(
                query=query,
                outcome=outcome,
                api_version=api_version,
                retrieved_at=fetched_at,
                status=ProviderStatus(
                    provider=self.identifier,
                    status=status_code(outcome, len(rows)),
                    result_count=len(rows),
                    fetched_at=None if http.synthetic else fetched_at,
                ),
                stats=FetchStats(
                    attempts=budget.attempts - attempts,
                    pages=pages,
                    raw_records=raw,
                    processed_records=processed,
                    normalized=len(rows),
                    invalid=invalid,
                    elapsed_seconds=budget.clock() - start,
                    http_status=http.last_status,
                ),
                warnings=tuple(sorted(warnings)),
            ),
            rows,
            normalization,
        )

    async def statuses(
        self,
        ids: Sequence[int],
        http: PublicHttp,
        pacer: RequestPacer,
    ) -> AvailabilityResult:
        known_ids = tuple(dict.fromkeys(IDS.validate_python(list(ids))))
        budget = http.budget
        start, attempts = budget.clock(), budget.attempts
        results: dict[int, StatusEntry] = {}
        batches = 0
        failed_ids = ()
        outcome = Outcome.COMPLETE if known_ids else Outcome.EMPTY
        for pos in range(0, len(known_ids), STATUS_BATCH_SIZE):
            batch = known_ids[pos : pos + STATUS_BATCH_SIZE]
            before_batch = budget.attempts
            try:
                payload = await http.get_jobicy(StatusRequest(ids=batch), pacer)
                page = StatusPage.model_validate(payload)
                returned = {entry.id: entry for entry in page.jobs}
                checked = timestamp(page.checkedAt)
                if (
                    checked is None
                    or len(returned) != len(page.jobs)
                    or page.count != len(batch)
                    or not returned.keys() <= set(batch)
                ):
                    raise ProviderFailure(Outcome.INVALID_RESPONSE)
            except (ProviderFailure, ValidationError) as error:
                outcome = (
                    error.outcome
                    if isinstance(error, ProviderFailure)
                    else Outcome.INVALID_RESPONSE
                )
                if budget.attempts > before_batch:
                    failed_ids = batch
                break
            batches += 1
            for identifier in batch:
                entry = returned.get(identifier)
                results[identifier] = StatusEntry(
                    id=identifier,
                    status=entry.status if entry else "unknown",
                    checked_at=checked if entry else None,
                )
        return AvailabilityResult(
            entries=tuple(results.values()),
            unchecked_ids=tuple(i for i in known_ids if i not in results),
            failed_ids=failed_ids,
            outcome=outcome,
            attempts=budget.attempts - attempts,
            batches=batches,
            elapsed_seconds=budget.clock() - start,
        )

    async def taxonomy(
        self,
        request: TaxonomyRequest,
        http: PublicHttp,
        pacer: RequestPacer,
    ) -> tuple[str, ...]:
        from careermatch.providers.jobicy.models import IndustryTerm, LocationTerm

        response = await http.get_jobicy(request, pacer)
        if not isinstance(response, dict) or not isinstance(response.get(request.kind), list):
            raise ProviderFailure(Outcome.INVALID_RESPONSE)
        terms = response[request.kind]
        if len(terms) > 2000:
            raise ProviderFailure(Outcome.RECORD_LIMIT)
        try:
            if request.kind == "locations":
                return tuple(dict.fromkeys(LocationTerm.model_validate(t).geoSlug for t in terms))
            return tuple(dict.fromkeys(IndustryTerm.model_validate(t).industrySlug for t in terms))
        except ValidationError:
            raise ProviderFailure(Outcome.INVALID_RESPONSE) from None


def deduplicate_feed(rows: list[FeedListing]) -> tuple[tuple[FeedListing, ...], int]:
    jobs, removed = deduplicate(row.job for row in rows)
    versions = defaultdict(list)
    for row in rows:
        versions[row.job.identity].append(row)
    result = []
    for job in jobs:
        group = versions[job.identity]
        candidates = (row for row in group if row.job == job)
        chosen = min(candidates, key=lambda row: row.metadata.model_dump_json())
        warnings = {notice for row in group for notice in row.warnings}
        if len({row.metadata for row in group}) > 1:
            warnings.add("CONFLICTING_PROVIDER_METADATA")
        if len({key(row.metadata.geography or "") for row in group}) > 1:
            warnings.add("CONFLICTING_GEOGRAPHY")
        result.append(
            FeedListing(
                job=chosen.job,
                metadata=chosen.metadata,
                queries=tuple(dict.fromkeys(query for row in group for query in row.queries)),
                warnings=tuple(sorted(warnings)),
            )
        )
    return tuple(result), removed
