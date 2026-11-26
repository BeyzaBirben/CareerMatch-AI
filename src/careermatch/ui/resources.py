import atexit
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from careermatch.services import CandidateService, ModelResources, RecommendationService
from careermatch.services.pool import read_pool
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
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
    if flow.expired or flow.result is None or flow.result.plan is None:
        return False
    now = service.repo.now()
    if any(item.fresh_until <= now for item in flow.result.recommendations):
        return False
    latest = read_pool(service.repo, flow.result.plan.filters, service.config.pool_budget, {})
    return latest.summary.selected_fingerprint == flow.result.pool.selected_fingerprint
