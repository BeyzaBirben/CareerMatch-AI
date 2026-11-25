import asyncio

import httpx
import pytest

from careermatch.providers import (
    Board,
    BoardCatalog,
    FetchLimits,
    JobDiscoveryService,
    ProviderRegistry,
)


@pytest.fixture
def board():
    def create(provider="lever", identifier=None, **changes):
        values = dict(
            id=identifier or provider,
            provider=provider,
            slug=identifier or provider,
            company="Synthetic Employer",
            careers_url="https://example.invalid/careers",
            instance="global" if provider == "lever" else None,
            enabled=True,
            verification="verified",
            reviewed_on="2026-11-25",
            retrieval_permission="approved",
            processing_permission="approved",
            references=["https://example.invalid/approval"],
        )
        return Board(**(values | changes))

    return create


@pytest.fixture
def fetch(board, offline_provider_http):
    def run(handler, *, boards=None, filters=None, **limits):
        boards = boards if boards is not None else [board()]
        tick = [0.0]

        async def sleep(seconds):
            tick[0] += seconds

        service = JobDiscoveryService(
            ProviderRegistry(BoardCatalog(boards=boards)),
            limits=FetchLimits(**limits),
            transport=httpx.MockTransport(handler),
            clock=lambda: tick[0],
            sleeper=sleep,
        )
        return asyncio.run(service.fetch_boards([b.id for b in boards], filters=filters))

    return run
