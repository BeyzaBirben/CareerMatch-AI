import asyncio

import httpx
import pytest

from careermatch.providers import FetchLimits, Outcome


@pytest.mark.parametrize(
    "status,outcome,attempts",
    [
        (401, Outcome.UNAUTHORIZED, 1),
        (403, Outcome.FORBIDDEN, 1),
        (404, Outcome.NOT_FOUND, 1),
        (429, Outcome.RATE_LIMITED, 3),
        (500, Outcome.UPSTREAM, 3),
        (502, Outcome.UPSTREAM, 3),
        (503, Outcome.UPSTREAM, 3),
        (504, Outcome.UPSTREAM, 3),
        (418, Outcome.UPSTREAM, 1),
        (302, Outcome.REDIRECT, 1),
    ],
)
def test_http_outcomes(fetch, status, outcome, attempts):
    def handler(request):
        assert request.url.host == "api.lever.co"
        return httpx.Response(status, headers={"Location": "https://attacker.invalid/private"})

    (row,) = fetch(handler).boards
    assert row.outcome == outcome and row.stats.attempts == attempts
    assert row.stats.http_status == status and not row.jobs


@pytest.mark.parametrize(
    "error,outcome",
    [
        (httpx.ConnectTimeout, Outcome.TIMEOUT),
        (httpx.ReadTimeout, Outcome.TIMEOUT),
        (httpx.ConnectError, Outcome.UPSTREAM),
    ],
)
def test_retryable_transport_failures(fetch, error, outcome):
    def handler(request):
        raise error("PRIVATE_MARKER", request=request)

    (row,) = fetch(handler).boards
    assert row.outcome == outcome and row.stats.attempts == 3
    assert "PRIVATE_MARKER" not in row.model_dump_json()


@pytest.mark.parametrize(
    "payload,outcome",
    [
        (httpx.Response(200, json=[]), Outcome.EMPTY),
        (httpx.Response(200, json={}), Outcome.INVALID_RESPONSE),
        (
            httpx.Response(200, content=b"[", headers={"content-type": "application/json"}),
            Outcome.INVALID_RESPONSE,
        ),
        (
            httpx.Response(200, content=b"[NaN]", headers={"content-type": "application/json"}),
            Outcome.INVALID_RESPONSE,
        ),
        (httpx.Response(200, json=["x" * 200]), Outcome.RESPONSE_LIMIT),
        (
            httpx.Response(200, content=b"[]", headers={"content-type": "text/html"}),
            Outcome.INVALID_RESPONSE,
        ),
    ],
)
def test_payload_is_validated_without_retry(fetch, payload, outcome):
    (row,) = fetch(lambda _: payload, max_response_bytes=128).boards
    assert row.outcome == outcome and row.stats.attempts == 1


class SizedStream(httpx.AsyncByteStream):
    def __init__(self):
        self.closed = False

    async def __aiter__(self):
        yield b" " * 65536
        yield b" " * 65536

    async def aclose(self):
        self.closed = True


def test_stream_cap_cleanup_and_encoding(fetch):
    stream = SizedStream()
    (row,) = fetch(
        lambda _: httpx.Response(200, stream=stream, headers={"content-type": "application/json"}),
        max_response_bytes=100_000,
    ).boards
    assert row.outcome == Outcome.RESPONSE_LIMIT and stream.closed
    encoded = httpx.Response(
        200,
        stream=SizedStream(),
        headers={"content-type": "application/json", "content-encoding": "gzip"},
    )
    (row,) = fetch(lambda _: encoded).boards
    assert row.outcome == Outcome.INVALID_RESPONSE


def test_retry_after_and_overall_deadline(fetch, board):
    def handler(_):
        return httpx.Response(429, headers={"Retry-After": "2"})

    (row,) = fetch(handler, deadline_seconds=1).boards
    assert row.outcome == Outcome.DEADLINE and row.stats.attempts == 1
    (row,) = fetch(handler, retry_after_max=1).boards
    assert row.outcome == Outcome.RATE_LIMITED and row.stats.attempts == 1
    boards = [board(identifier="first"), board(identifier="second")]
    first, second = fetch(handler, boards=boards, max_attempts=2).boards
    assert first.stats.attempts == 2 and second.stats.attempts == 0
    assert first.outcome == second.outcome == Outcome.ATTEMPT_LIMIT


def test_deadline_cancels_slow_transport(fetch):
    async def slow(_):
        await asyncio.sleep(1)
        return httpx.Response(200, json=[])

    (row,) = fetch(slow, deadline_seconds=0.02).boards
    assert row.outcome == Outcome.DEADLINE and row.stats.attempts == 1


@pytest.mark.parametrize(
    "params",
    [
        {"max_boards": 0},
        {"max_pages": True},
        {"max_records": 5001},
        {"max_attempts": 0},
        {"deadline_seconds": float("inf")},
        {"max_response_bytes": 127},
        {"max_description_chars": 31},
    ],
)
def test_invalid_limits(params):
    with pytest.raises(ValueError):
        FetchLimits(**params)
