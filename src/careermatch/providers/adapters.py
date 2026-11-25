from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, ClassVar, Protocol

from careermatch.providers.config import Board, ProviderName
from careermatch.providers.http import PublicHttp, board_gate
from careermatch.providers.models import (
    BoardResult,
    Capabilities,
    FetchStats,
    Outcome,
    ProviderFailure,
)
from careermatch.providers.records import normalize_record, record_id
from careermatch.providers.selection import deduplicate
from careermatch.schemas import ProviderStatus, ProviderStatusCode, SourceState


class JobProvider(Protocol):
    capabilities: Capabilities

    async def fetch_board(self, board: Board, http: PublicHttp) -> BoardResult: ...


def status_code(outcome: Outcome, jobs: int) -> ProviderStatusCode:
    if outcome in (Outcome.EMPTY, Outcome.COMPLETE):
        return ProviderStatusCode.SUCCESS
    if jobs:
        return ProviderStatusCode.PARTIAL_SUCCESS
    if outcome in (Outcome.UNAUTHORIZED, Outcome.FORBIDDEN):
        return ProviderStatusCode.AUTHENTICATION_ERROR
    if outcome == Outcome.RATE_LIMITED:
        return ProviderStatusCode.RATE_LIMITED
    if outcome in (
        Outcome.INVALID_RESPONSE,
        Outcome.INVALID_RECORDS,
        Outcome.UPSTREAM,
        Outcome.REDIRECT,
        Outcome.INVALID_CONFIGURATION,
        Outcome.BAD_REQUEST,
        Outcome.METHOD_NOT_ALLOWED,
    ):
        return ProviderStatusCode.ERROR
    return ProviderStatusCode.UNAVAILABLE


def unavailable(board: Board, outcome: Outcome) -> BoardResult:
    return BoardResult(
        board=board,
        outcome=outcome,
        status=ProviderStatus(provider=board.provider, status=status_code(outcome, 0)),
    )


def page_ids(page: list[Any], provider: ProviderName) -> frozenset[str]:
    identities = set()
    for record in page:
        try:
            identities.add(record_id(record, provider))
        except ValueError:
            continue
    return frozenset(identities)


class BoardProvider:
    capabilities: ClassVar[Capabilities]

    def __init__(self, *, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self.now = now

    def unpack(self, payload: Any) -> tuple[list[Any], bool]:
        raise NotImplementedError

    async def fetch_board(self, board: Board, http: PublicHttp) -> BoardResult:
        board = Board.model_validate(board)
        if board.provider != self.capabilities.provider:
            return unavailable(board, Outcome.UNSUPPORTED)
        if outcome := board_gate(board):
            return unavailable(board, outcome)
        budget = http.budget
        limits = budget.limits
        start = budget.clock()
        previous_attempts = budget.attempts
        http.last_status = None
        fetched_at = None
        pages = raw = processed = invalid = 0
        jobs = []
        warnings = set()
        seen_pages = set()
        state = SourceState.DEMO if http.synthetic else SourceState.LIVE
        outcome = Outcome.COMPLETE
        max_pages = limits.max_pages if self.capabilities.pagination else 1
        try:
            for _ in range(max_pages):
                capacity = min(
                    limits.max_board_records - processed, limits.max_records - budget.records
                )
                if capacity <= 0:
                    raise ProviderFailure(Outcome.RECORD_LIMIT)
                page_size = min(limits.page_size, capacity)
                payload = await http.get(board, skip=raw, limit=page_size)
                fetched_at = self.now()
                page, incomplete = self.unpack(payload)
                pages += 1
                raw += len(page)
                if self.capabilities.pagination:
                    identities = page_ids(page, board.provider)
                    if identities and identities in seen_pages:
                        raise ProviderFailure(Outcome.REPEATED_PAGE)
                    if identities:
                        seen_pages.add(identities)
                take = min(capacity, page_size) if self.capabilities.pagination else capacity
                for record in page[:take]:
                    budget.remaining_time()
                    budget.records += 1
                    processed += 1
                    try:
                        job, notices = normalize_record(
                            board, record, fetched_at, state, limits.max_description_chars
                        )
                    except (ValueError, TypeError):
                        invalid += 1
                    else:
                        jobs.append(job)
                        warnings.update(notices)
                budget.remaining_time()
                if incomplete or len(page) > take:
                    raise ProviderFailure(Outcome.RECORD_LIMIT)
                if not self.capabilities.pagination or len(page) < page_size:
                    break
                if processed == limits.max_board_records or budget.records == limits.max_records:
                    raise ProviderFailure(Outcome.RECORD_LIMIT)
            else:
                raise ProviderFailure(Outcome.PAGE_LIMIT)
        except ProviderFailure as error:
            outcome = error.outcome
        if invalid:
            warnings.add("INVALID_RECORDS")
            if outcome == Outcome.COMPLETE:
                outcome = Outcome.INVALID_RECORDS
        if outcome == Outcome.COMPLETE and not jobs:
            outcome = Outcome.EMPTY
        unique, duplicates = deduplicate(jobs)
        return BoardResult(
            board=board,
            jobs=unique,
            outcome=outcome,
            warnings=tuple(sorted(warnings)),
            status=ProviderStatus(
                provider=board.provider,
                status=status_code(outcome, len(unique)),
                fetched_at=fetched_at if state == SourceState.LIVE else None,
                result_count=len(unique),
            ),
            retrieved_at=fetched_at,
            stats=FetchStats(
                attempts=budget.attempts - previous_attempts,
                pages=pages,
                raw_records=raw,
                processed_records=processed,
                normalized=len(jobs),
                invalid=invalid,
                duplicates=duplicates,
                elapsed_seconds=budget.clock() - start,
                http_status=http.last_status,
            ),
        )


class LeverProvider(BoardProvider):
    capabilities = Capabilities(provider="lever", pagination=True)

    def unpack(self, payload: Any) -> tuple[list[Any], bool]:
        if not isinstance(payload, list):
            raise ProviderFailure(Outcome.INVALID_RESPONSE)
        return payload, False


class GreenhouseProvider(BoardProvider):
    capabilities = Capabilities(provider="greenhouse", pagination=False)

    def unpack(self, payload: Any) -> tuple[list[Any], bool]:
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise ProviderFailure(Outcome.INVALID_RESPONSE)
        jobs = payload["jobs"]
        if "meta" not in payload:
            return jobs, False
        meta = payload["meta"]
        total = meta.get("total") if isinstance(meta, dict) else None
        if type(total) is not int or total < len(jobs):
            raise ProviderFailure(Outcome.INVALID_RESPONSE)
        return jobs, total > len(jobs)
