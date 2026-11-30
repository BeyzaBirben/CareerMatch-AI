import pytest

from careermatch.matching.hybrid.config import Weights
from careermatch.planning import SearchPreferences
from careermatch.services import (
    CandidateService,
    ModelResources,
    RecommendationOptions,
    RecommendationService,
)
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.repository import JobRepository
from scripts.benchmark_storage import SyntheticBackend
from scripts.recommendation_demo import demo_discovery, resume


@pytest.mark.parametrize("version", ["experimental-1.1.0", "experimental-1.2.0"])
def test_experimental_service_preserves_contract_and_job_cache(
    tmp_path, offline_provider_http, version
):
    repo = JobRepository(Database(StorageConfig(path=tmp_path / "demo.sqlite3", mode="demo")))
    weights = Weights(retrieval=0.4, skills=0.4, experience=0.15, role=0.05)
    resources = ModelResources(
        repo,
        demo_backend=SyntheticBackend(),
        profile=version,
        weights=weights if version == "experimental-1.1.0" else None,
    )
    service = RecommendationService(repo, resources=resources, discovery=demo_discovery(repo.now))
    try:
        service.initialize_storage()
        candidate = CandidateService().analyze_resume(*resume()).profile
        prefs = SearchPreferences(selected_roles=["Backend Developer"])
        result = service.recommend(candidate, prefs, RecommendationOptions(mode="live_if_due"))
        assert result.status == "success" and result.recommendations
        assert result.recommendations[0].quality.configured_weights == weights
        assert result.model_ids["matching_profile"] == version
        again = service.recommend(candidate, prefs)
        assert again.sync.attempts == 0 and again.cache.hits > 0
        assert result.recommendations == again.recommendations
    finally:
        service.close()
