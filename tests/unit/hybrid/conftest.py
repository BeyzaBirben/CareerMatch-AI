import pytest

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.schemas import CandidateProfile, CanonicalJob


@pytest.fixture(scope="module")
def baseline():
    corpus, _, _ = load_evaluation_fixtures()
    return TfidfBaseline().fit(corpus)


@pytest.fixture
def ranker(baseline, semantic_backend):
    return HybridRanker(baseline, SemanticEncoder(backend=semantic_backend))


@pytest.fixture
def job():
    def make(description="", key="one", **kwargs):
        values = {
            "source": "demo",
            "source_state": "demo",
            "external_id": key,
            "description": description,
            "title": "Backend Developer",
            "fetched_at": "2026-11-24T00:00:00Z",
            "description_quality": "full" if description else "missing",
        }
        return CanonicalJob(**(values | kwargs))

    return make


@pytest.fixture
def candidate():
    def make(text="I built Python services.", **kwargs):
        return CandidateProfile(clean_text=text, source_file_type="pdf", **kwargs)

    return make
