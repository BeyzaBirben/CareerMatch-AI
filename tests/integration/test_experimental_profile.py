import pytest

from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.hybrid.config import Weights
from careermatch.matching.hybrid.enhanced import EnhancedRanker
from careermatch.matching.hybrid.revised import RevisedRanker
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

SELECTED = Weights(retrieval=0.4, skills=0.4, experience=0.15, role=0.05)


@pytest.mark.parametrize(
    ("version", "override", "expected", "source", "ranker"),
    [
        (None, None, Weights(), "named_default", HybridRanker),
        ("legacy", None, Weights(), "named_default", HybridRanker),
        ("legacy", Weights(), Weights(), "explicit_selected", HybridRanker),
        ("experimental-1.1.0", None, SELECTED, "named_default", EnhancedRanker),
        ("experimental-1.2.0", None, SELECTED, "named_default", RevisedRanker),
        ("experimental-1.1.0", SELECTED, SELECTED, "explicit_selected", EnhancedRanker),
        ("experimental-1.1.0", Weights(), Weights(), "custom", EnhancedRanker),
        ("experimental-1.2.0", Weights(), Weights(), "custom", RevisedRanker),
    ],
)
def test_experimental_service_preserves_contract_and_job_cache(
    tmp_path, offline_provider_http, version, override, expected, source, ranker
):
    repo = JobRepository(Database(StorageConfig(path=tmp_path / "demo.sqlite3", mode="demo")))
    options = {"profile": version} if version is not None else {}
    resources = ModelResources(repo, demo_backend=SyntheticBackend(), weights=override, **options)
    service = RecommendationService(repo, resources=resources, discovery=demo_discovery(repo.now))
    try:
        service.initialize_storage()
        candidate = CandidateService().analyze_resume(*resume()).profile
        prefs = SearchPreferences(selected_roles=["Backend Developer"])
        result = service.recommend(candidate, prefs, RecommendationOptions(mode="live_if_due"))
        assert result.status == "success" and result.recommendations
        assert all(row.quality.configured_weights == expected for row in result.recommendations)
        assert result.model_dump()["model_ids"]["weights_source"] == source
        assert result.model_ids["matching_profile"] == (version or "legacy")
        english = resources.ranker("en", {}, {}, {})
        assert type(english) is ranker
        turkish = service.recommend(candidate, prefs, RecommendationOptions(language="tr"))
        assert turkish.status == "success" and turkish.cache.hits == len(result.recommendations)
        localized = resources.ranker("tr", {}, {}, {})
        assert type(localized) is ranker and localized is not english
        assert localized.config.language == "tr" and english.config.language == "en"
        assert localized.encoder is english.encoder
        again = service.recommend(candidate, prefs)
        assert again.sync.attempts == 0 and again.cache.hits > 0
        assert result.recommendations == again.recommendations
        assert resources.ranker("en", {}, {}, {}) is english
        resources.reset()
        restored = service.recommend(candidate, prefs)
        assert restored.recommendations == again.recommendations
        assert restored.cache.misses == 0 and restored.counts["encoder_initializations"] == 1
        assert resources.ranker("en", {}, {}, {}) is not english
    finally:
        service.close()


@pytest.mark.parametrize(
    ("profile", "weights"),
    [
        ("unknown", None),
        ("legacy", SELECTED),
        ("experimental-1.2.0", {"retrieval": 0.9}),
        ("experimental-1.1.0", {"skills": float("nan")}),
    ],
)
def test_rejects_invalid_resource_configuration(tmp_path, profile, weights):
    repo = JobRepository(Database(StorageConfig(path=tmp_path / "demo.sqlite3", mode="demo")))
    with pytest.raises(ValueError):
        ModelResources(repo, profile=profile, weights=weights)
