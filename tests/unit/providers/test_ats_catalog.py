import asyncio

import httpx
import pytest

from careermatch.providers import (
    BoardCatalog,
    JobDiscoveryService,
    Outcome,
    ProviderRegistry,
    load_board_catalog,
)
from careermatch.providers.http import endpoint


@pytest.mark.parametrize(
    "provider,instance,host",
    [
        ("lever", "global", "api.lever.co"),
        ("lever", "eu", "api.eu.lever.co"),
        ("greenhouse", None, "boards-api.greenhouse.io"),
    ],
)
def test_catalog_and_fixed_hosts(board, provider, instance, host):
    entry = board(provider, instance=instance)
    url = endpoint(entry, 2, 3)
    assert url.host == host and url.scheme == "https"
    assert dict(url.params) == (
        {"mode": "json", "skip": "2", "limit": "3"} if provider == "lever" else {"content": "true"}
    )


@pytest.mark.parametrize(
    "values",
    [
        {"slug": "../secret"},
        {"slug": "a%2fb"},
        {"slug": "example.invalid/path"},
        {"slug": "x?token=y"},
        {"instance": "local"},
        {"careers_url": "http://example.invalid"},
        {"provider": "ashby"},
        {"careers_url": "https://name:password@example.invalid"},
        {"references": []},
        {"reviewed_on": None},
        {"endpoint": "https://evil.invalid"},
    ],
)
def test_reject_invalid_board(board, values):
    if "provider" in values:
        with pytest.raises(ValueError):
            BoardCatalog(boards=[board().model_dump() | values])
    else:
        with pytest.raises(ValueError):
            board(**values)


def test_duplicate_board_catalog_and_selection(board):
    a = board()
    with pytest.raises(ValueError):
        BoardCatalog(boards=[a, a])
    with pytest.raises(ValueError):
        BoardCatalog(boards=[a, board(identifier="other", slug=a.slug)])
    catalog = BoardCatalog(boards=[a])
    with pytest.raises(ValueError):
        catalog.select("https://api.lever.co/v0/postings/example")


@pytest.mark.parametrize(
    "changes,outcome",
    [
        ({"enabled": False}, Outcome.DISABLED),
        ({"verification": "unverified"}, Outcome.UNVERIFIED),
        ({"retrieval_permission": "unresolved"}, Outcome.PERMISSION_REQUIRED),
        ({"processing_permission": "prohibited"}, Outcome.PERMISSION_REQUIRED),
    ],
)
def test_gate_prevents_any_request(fetch, board, changes, outcome):
    def forbidden(request):
        pytest.fail(str(request))

    (row,) = fetch(forbidden, boards=[board(**changes)]).boards
    assert row.outcome == outcome and row.stats.attempts == 0


def test_no_network_on_default_live_or_catalog(board, offline_provider_http):
    catalog = load_board_catalog()
    assert all(not entry.enabled for entry in catalog.boards)
    registry = ProviderRegistry(BoardCatalog(boards=[board()]))
    with pytest.raises(ValueError):
        asyncio.run(JobDiscoveryService(registry).fetch_boards(["lever"]))
    injected = JobDiscoveryService(
        registry, transport=httpx.MockTransport(lambda _: pytest.fail("network"))
    )
    with pytest.raises(ValueError):
        asyncio.run(injected.fetch_boards(["lever"], live=True))
