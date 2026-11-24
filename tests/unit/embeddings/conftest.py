from datetime import UTC, datetime

import pytest

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.schemas import CanonicalJob


@pytest.fixture(autouse=True)
def offline(offline_network: None) -> None:
    pass


@pytest.fixture
def encoder(semantic_backend):
    return SemanticEncoder(backend=semantic_backend)


@pytest.fixture
def job_factory():
    def make(
        identifier, title="Backend Developer", description="Python FastAPI PostgreSQL", state="demo"
    ):
        return CanonicalJob(
            source="demo" if state == "demo" else "synthetic-provider",
            external_id=identifier,
            title=title,
            description=description,
            description_quality="full" if description else "missing",
            source_state=state,
            fetched_at=datetime(2026, 11, 24, tzinfo=UTC),
            url="https://jobs.example.invalid/" + identifier
            if state in ("live", "cached")
            else None,
        )

    return make
