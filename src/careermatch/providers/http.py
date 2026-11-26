import asyncio
import json
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from threading import Lock
from time import monotonic
from typing import Any

import httpx

from careermatch.providers.config import SLUG, Board, FetchLimits
from careermatch.providers.jobicy.config import (
    FeedRequest,
    JobicyRequest,
    StatusRequest,
    TaxonomyRequest,
)
from careermatch.providers.models import Outcome, ProviderFailure

HOSTS = {
    ("lever", "global"): "api.lever.co",
    ("lever", "eu"): "api.eu.lever.co",
    ("greenhouse", None): "boards-api.greenhouse.io",
}
RETRYABLE = {429, 500, 502, 503, 504}
STATUS_OUTCOMES = {
    400: Outcome.BAD_REQUEST,
    405: Outcome.METHOD_NOT_ALLOWED,
    401: Outcome.UNAUTHORIZED,
    403: Outcome.FORBIDDEN,
    404: Outcome.NOT_FOUND,
    429: Outcome.RATE_LIMITED,
}


def board_gate(board: Board) -> Outcome | None:
    if not board.enabled:
        return Outcome.DISABLED
    if board.verification != "verified":
        return Outcome.UNVERIFIED
    if board.retrieval_permission != "approved" or board.processing_permission != "approved":
        return Outcome.PERMISSION_REQUIRED
    return None


def endpoint(board: Board, skip: int, limit: int) -> httpx.URL:
    host = HOSTS.get((board.provider, board.instance))
    if host is None or not SLUG.fullmatch(board.slug):
        raise ProviderFailure(Outcome.INVALID_CONFIGURATION)
    if board.provider == "lever":
        if (
            type(skip) is not int
            or type(limit) is not int
            or not 0 <= skip <= 5000
            or not 1 <= limit <= 100
        ):
            raise ProviderFailure(Outcome.INVALID_CONFIGURATION)
        return httpx.URL(
            f"https://{host}/v0/postings/{board.slug}",
            params={"mode": "json", "skip": skip, "limit": limit},
        )
    return httpx.URL(f"https://{host}/v1/boards/{board.slug}/jobs", params={"content": "true"})


@dataclass
class Budget:
    limits: FetchLimits
    clock: Callable[[], float] = monotonic
    attempts: int = field(default=0, init=False)
    records: int = field(default=0, init=False)
    next_request: dict[str, float] = field(default_factory=dict, init=False)
    deadline: float = field(init=False)

    def __post_init__(self) -> None:
        self.deadline = self.clock() + self.limits.deadline_seconds

    def remaining_time(self) -> float:
        remaining = self.deadline - self.clock()
        if remaining <= 0:
            raise ProviderFailure(Outcome.DEADLINE)
        return remaining


def retry_after(value: str | None, now: datetime) -> float | None:
    if value is None:
        return None
    if value.isascii() and value.isdigit():
        return float(value)
    try:
        until = parsedate_to_datetime(value)
        return max(0.0, (until - now).total_seconds()) if until.utcoffset() is not None else None
    except (TypeError, ValueError, OverflowError):
        return None


def reject_constant(value: str) -> None:
    raise ValueError("Invalid JSON constant.")


class RequestPacer:
    def __init__(self) -> None:
        self._lock = Lock()
        self._next = float("-inf")

    def reserve(self, now: float, interval: float) -> float:
        with self._lock:
            delay = self._next - now
            if delay <= 0:
                self._next = now + interval
            return max(0.0, delay)

    def remaining_delay(self, now: float) -> float:
        with self._lock:
            return max(0.0, self._next - now)

    def defer(self, until: float) -> None:
        with self._lock:
            self._next = max(self._next, until)


JOBICY_PACER = RequestPacer()


class PublicHttp:
    def __init__(
        self,
        budget: Budget,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.budget = budget
        self.now = now
        self.sleeper = sleeper
        self.synthetic = transport is not None
        self.last_status: int | None = None
        self.wait_seconds = 0.0
        limits = budget.limits
        self.client = httpx.AsyncClient(
            transport=transport,
            verify=True,
            trust_env=False,
            follow_redirects=False,
            timeout=httpx.Timeout(limits.read_timeout, connect=limits.connect_timeout),
            limits=httpx.Limits(max_connections=3, max_keepalive_connections=3),
        )

    async def __aenter__(self) -> "PublicHttp":
        await self.client.__aenter__()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.client.__aexit__(*exc)

    async def get(self, board: Board, *, skip: int = 0, limit: int = 50) -> Any:
        if gate := board_gate(Board.model_validate(board)):
            raise ProviderFailure(gate)
        return await self._get(endpoint(board, skip, limit))

    async def get_jobicy(self, request: JobicyRequest, pacer: RequestPacer) -> Any:
        if isinstance(request, FeedRequest):
            request = FeedRequest.model_validate(request)
            params = request.query.model_dump()
            if request.cursor is not None:
                params["cursor"] = request.cursor
            path = "/api/jobs"
        elif isinstance(request, StatusRequest):
            request = StatusRequest.model_validate(request)
            params = {"ids": ",".join(map(str, request.ids))}
            path = "/api/jobs/status"
        elif isinstance(request, TaxonomyRequest):
            request = TaxonomyRequest.model_validate(request)
            params = {"get": request.kind}
            path = "/api/jobs"
        else:
            raise ProviderFailure(Outcome.INVALID_CONFIGURATION)
        url = httpx.URL("https://jobicy.com" + path, params=params)
        return await self._get(url, pacer=pacer)

    async def _wait(self, url: httpx.URL, pacer: RequestPacer | None) -> float:
        clock = self.budget.clock
        interval = self.budget.limits.pacing
        while True:
            remaining = self.budget.remaining_time()
            delay = (
                pacer.reserve(clock(), max(1.0, interval))
                if pacer
                else self.budget.next_request.get(url.host, 0) - clock()
            )
            if delay <= 0:
                return remaining
            if delay >= remaining:
                raise ProviderFailure(Outcome.DEADLINE)
            start = clock()
            async with asyncio.timeout(remaining):
                await self.sleeper(delay)
            self.wait_seconds += clock() - start

    async def _get(self, url: httpx.URL, *, pacer: RequestPacer | None = None) -> Any:
        limits = self.budget.limits
        self.last_status = None
        for retry in range(limits.retries + 1):
            if self.budget.attempts >= limits.max_attempts:
                raise ProviderFailure(Outcome.ATTEMPT_LIMIT)
            try:
                remaining = await self._wait(url, pacer)
                self.budget.attempts += 1
                self.budget.next_request[url.host] = self.budget.clock() + limits.pacing
                self.last_status = None
                async with asyncio.timeout(remaining):
                    response = await self.client.send(
                        httpx.Request(
                            "GET",
                            url,
                            headers={
                                "Accept": "application/json",
                                "Accept-Encoding": "identity",
                                "User-Agent": "CareerMatch-AI/0.1",
                            },
                        ),
                        stream=True,
                        follow_redirects=False,
                    )
                    try:
                        self.last_status = response.status_code
                        if self.last_status == 200:
                            return await self._read_json(response)
                        if 300 <= self.last_status < 400:
                            raise ProviderFailure(Outcome.REDIRECT)
                        outcome = STATUS_OUTCOMES.get(self.last_status, Outcome.UPSTREAM)
                        if self.last_status not in RETRYABLE:
                            raise ProviderFailure(outcome)
                        wait = retry_after(response.headers.get("retry-after"), self.now())
                    finally:
                        await response.aclose()
            except TimeoutError:
                raise ProviderFailure(Outcome.DEADLINE) from None
            except httpx.TimeoutException:
                outcome, wait = Outcome.TIMEOUT, None
            except (httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError):
                outcome, wait = Outcome.UPSTREAM, None
            except httpx.HTTPError:
                raise ProviderFailure(Outcome.UPSTREAM) from None
            if wait is None:
                wait = max(limits.pacing, 0.25 * 2**retry)
            self.budget.next_request[url.host] = max(
                self.budget.next_request[url.host], self.budget.clock() + wait
            )
            if pacer is not None and math.isfinite(wait):
                pacer.defer(self.budget.clock() + wait)
            if retry == limits.retries or not math.isfinite(wait) or wait > limits.retry_after_max:
                raise ProviderFailure(outcome)
        raise AssertionError("Retry loop must return or raise.")

    async def _read_json(self, response: httpx.Response) -> Any:
        cap = self.budget.limits.max_response_bytes
        if response.headers.get("content-encoding", "identity").strip().lower() != "identity":
            raise ProviderFailure(Outcome.INVALID_RESPONSE)
        length = response.headers.get("content-length")
        if length is not None and (
            not length.isascii() or not length.isdigit() or len(length) > 18
        ):
            raise ProviderFailure(Outcome.INVALID_RESPONSE)
        if length is not None and int(length) > cap:
            raise ProviderFailure(Outcome.RESPONSE_LIMIT)
        if (
            response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            != "application/json"
        ):
            raise ProviderFailure(Outcome.INVALID_RESPONSE)
        data = bytearray()
        async for chunk in response.aiter_bytes(chunk_size=65536):
            if len(data) + len(chunk) > cap:
                raise ProviderFailure(Outcome.RESPONSE_LIMIT)
            data.extend(chunk)
        try:
            payload = json.loads(data, parse_constant=reject_constant)
        except (ValueError, RecursionError):
            raise ProviderFailure(Outcome.INVALID_RESPONSE) from None
        self.budget.remaining_time()
        return payload
