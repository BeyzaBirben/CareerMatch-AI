import pytest

from careermatch.planning import QueryPlanner, SearchPreferences
from careermatch.schemas import CandidateProfile


@pytest.fixture(autouse=True)
def no_network(offline_network: None) -> None:
    pass


@pytest.fixture(scope="module")
def planner() -> QueryPlanner:
    return QueryPlanner()


@pytest.fixture
def candidate() -> CandidateProfile:
    return CandidateProfile(
        source_file_type="pdf",
        clean_text="Fictional Person fictional@example.invalid +90 555 000 0000\n"
        "Skills: Python, FastAPI, PostgreSQL, Docker, REST API",
        detected_skills=["Python", "FastAPI", "PostgreSQL", "Docker", "REST API"],
        confirmed_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        education_summary="Fictional University",
    )


@pytest.fixture
def search_profile(planner, candidate):
    return planner.prepare(candidate, SearchPreferences(selected_roles=["Backend Developer"]))
