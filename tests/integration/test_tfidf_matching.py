import json

import pytest

from careermatch.matching import (
    TfidfBaseline,
    build_job_index,
    load_baseline,
    rank_job_index,
    rank_jobs,
    save_baseline,
)
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.skills import enrich_candidate_skills

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize("kind", ["pdf", "docx"])
@pytest.mark.parametrize(
    ("case_id", "text"),
    [
        (
            "english_backend",
            "Experienced in Python backend development REST APIs FastAPI PostgreSQL.",
        ),
        (
            "turkish_backend",
            "Python ve FastAPI ile backend servisleri geliştirdim. PostgreSQL kullandım.",
        ),
    ],
)
def test_document_to_tfidf_ranking(
    kind, case_id, text, pdf_factory, docx_factory, tmp_path, caplog, capsys
):
    corpus, cases, _ = load_evaluation_fixtures()
    case = next(case for case in cases if case.id == case_id)
    private = "SYNTHETIC_PRIVATE_SENTINEL synthetic@example.invalid +90 555 000 0000"
    content = (
        pdf_factory(pages=(private + "\n" + text,))
        if kind == "pdf"
        else (docx_factory(paragraphs=(private, text)))
    )
    candidate = enrich_candidate_skills(
        create_candidate_profile(parse_resume(content, "synthetic." + kind))
    )
    baseline = TfidfBaseline().fit(corpus)
    original_idf = baseline.idf
    jobs = case.canonical_jobs()
    index = build_job_index(baseline, jobs)
    results = rank_job_index(baseline, candidate, index)
    assert results[0].job.external_id == "strong"
    assert results == rank_job_index(baseline, candidate, index)
    assert results == rank_jobs(baseline, candidate, jobs)
    assert baseline.idf.tolist() == original_idf.tolist()
    assert "synthetic_private_sentinel" not in baseline.vocabulary
    assert all(result.job.source_state == "demo" for result in results)
    assert candidate.confirmed_skills == ()
    assert "Python" in candidate.detected_skills
    artifact = save_baseline(baseline, root=tmp_path)
    restored = load_baseline(artifact, trusted_root=tmp_path)
    assert results == rank_jobs(restored, candidate, jobs)
    serialized = json.dumps([result.model_dump(mode="json") for result in results])
    serialized += artifact.read_text("utf-8") + caplog.text + capsys.readouterr().out
    assert str(candidate.profile_id) not in serialized
    assert "SYNTHETIC_PRIVATE_SENTINEL" not in serialized
    assert "synthetic@example.invalid" not in serialized
    assert "+90 555" not in serialized
    assert candidate.clean_text not in serialized


def test_cross_language_requires_shared_lexical_features():
    corpus, cases, _ = load_evaluation_fixtures()
    model = TfidfBaseline().fit(corpus)
    case = next(case for case in cases if case.id == "cross_language_no_shared")
    results = rank_jobs(model, case.candidate_text, case.canonical_jobs())
    relevant = next(result for result in results if result.job.external_id == "z_relevant")
    assert relevant.cosine_similarity == 0
    assert results[0].job.external_id != "z_relevant"


def test_fixture_suite_has_no_restricted_dataset_dependency():
    corpus, cases, _ = load_evaluation_fixtures()
    assert corpus.source == "synthetic"
    assert corpus.approved is True
    assert all(job.source == "demo" for case in cases for job in case.canonical_jobs())
