import pytest

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker, HybridRankingConfig
from careermatch.matching.hybrid.evaluation import load_cases
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.planning import SearchPreferences
from careermatch.schemas import CanonicalJob
from careermatch.skills import enrich_candidate_skills

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize("fmt,lang", [("pdf", "en"), ("docx", "tr")])
def test_parse_to_explained_ranked_jobs(
    fmt, lang, pdf_factory, docx_factory, semantic_backend, tmp_path, monkeypatch, caplog
):
    sentinel = "PRIVATE_SYNTHETIC_ID"
    text = {
        "en": "I built Python and FastAPI services. I used Docker.",
        "tr": "Python ve FastAPI ile servis geliştirdim. Docker kullandım.",
    }[lang]
    paragraphs = (sentinel, text)
    data = pdf_factory(pages=paragraphs) if fmt == "pdf" else docx_factory(paragraphs=paragraphs)
    profile = enrich_candidate_skills(
        create_candidate_profile(parse_resume(data, "synthetic." + fmt))
    )
    preferences = SearchPreferences(
        selected_roles=["Backend Developer"],
        accepted_detected_skills=["Python"],
        excluded_skills=["Docker"],
    )
    corpus, _, _ = load_evaluation_fixtures()
    ranker = HybridRanker(
        TfidfBaseline().fit(corpus),
        SemanticEncoder(backend=semantic_backend),
        HybridRankingConfig(language=lang),
    )
    shared = {
        "source": "example",
        "source_state": "cached",
        "fetched_at": "2026-11-24T00:00:00Z",
        "title": "Backend Developer",
        "description": text,
        "description_quality": "full",
    }
    jobs = [
        CanonicalJob(
            **shared,
            external_id=key,
            url="https://example.invalid/" + key,
            required_skills=req,
            years_required=2,
        )
        for key, req in [("aligned", ["Python", "FastAPI"]), ("hard", ["Java", "Docker"])]
    ]
    jobs.append(
        CanonicalJob(
            **(shared | {"description": "", "description_quality": "missing"}),
            external_id="limited",
            url="https://example.invalid/limited",
        )
    )
    monkeypatch.chdir(tmp_path)
    index = ranker.build_index(jobs)
    calls = len(semantic_backend.calls)
    result = ranker.rank(profile, index, preferences=preferences)
    assert len(semantic_backend.calls) == calls + 1
    assert result == ranker.rank(profile, index, preferences=preferences)
    by_id = {row.job.external_id: row for row in result}
    good, bad, limited = (by_id[k] for k in ("aligned", "hard", "limited"))
    assert (
        good.retrieval.semantic == bad.retrieval.semantic
        and good.retrieval.lexical == bad.retrieval.lexical
    )
    assert good.rank < bad.rank and good.components.experience is None
    assert set(good.skills.matched_required) == {"Python", "FastAPI"}
    assert set(bad.skills.missing_required) == {"Java", "Docker"}
    assert any(o.name == "Docker" and o.evidence == "excluded" for o in bad.skills.observations)
    assert "TITLE_ONLY_JOB" in limited.reason_codes and limited.skills.score is None
    converted = good.to_ranked_job()
    assert converted.job == jobs[0] and converted.final_score == good.final_score
    assert (
        converted.role_score == 1 and converted.semantic_score == good.retrieval.normalized_semantic
    )
    assert not profile.confirmed_skills
    for row in result:
        serialized = row.model_dump_json() + row.to_ranked_job().model_dump_json() + caplog.text
        assert sentinel not in serialized and str(profile.profile_id) not in serialized
    assert not list(tmp_path.iterdir())


def test_unrelated_pool_can_still_have_top_rank(semantic_backend):
    case = next(c for c in load_cases("development") if c.identifier == "ceramics")
    corpus, _, _ = load_evaluation_fixtures()
    ranker = HybridRanker(TfidfBaseline().fit(corpus), SemanticEncoder(backend=semantic_backend))
    rows = ranker.rank(case.profile, ranker.build_index(case.jobs))
    assert not any(case.labels.values())
    assert rows[0].rank == 1 and rows[0].final_score is not None
    assert not any(r.skills.matched_required for r in rows)
