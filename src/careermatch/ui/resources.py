import atexit
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from careermatch.services import CandidateService, ModelResources, RecommendationService
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from careermatch.ui.evidence import current_pool
from careermatch.ui.session import Workflow


@st.cache_resource(show_spinner=False)
def candidate_service() -> CandidateService:
    return CandidateService()


@st.cache_resource(show_spinner=False)
def ranking_service(source: str) -> RecommendationService:
    if source == "live":
        service = RecommendationService()
    elif source in ("demo", "test"):
        from scripts.benchmark_storage import SyntheticBackend
        from scripts.recommendation_demo import demo_discovery

        directory = TemporaryDirectory(prefix="careermatch-demo-")
        atexit.register(directory.cleanup)
        repo = JobRepository(
            Database(StorageConfig(path=Path(directory.name) / "jobs.sqlite3", mode="demo"))
        )
        service = RecommendationService(
            repo,
            resources=ModelResources(
                repo, demo_backend=SyntheticBackend() if source == "test" else None
            ),
            discovery=demo_discovery(repo.now),
        )
        service.initialize_storage()
    else:
        raise ValueError("Unknown source")
    atexit.register(service.close)
    return service


def current_snapshot(flow: Workflow, service: RecommendationService) -> bool:
    return current_pool(flow, service) is not None
