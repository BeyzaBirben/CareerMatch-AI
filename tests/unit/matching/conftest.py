from datetime import UTC, datetime

import pytest

from careermatch.matching import TfidfBaseline
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.schemas import CanonicalJob


@pytest.fixture(autouse=True)
def offline(offline_network: None) -> None:
    pass


@pytest.fixture(scope="module")
def training():
    return load_evaluation_fixtures()[0]


@pytest.fixture(scope="module")
def baseline(training):
    return TfidfBaseline().fit(training)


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
            work_mode="remote",
            employment_type="full_time",
            country="Türkiye",
        )

    return make
