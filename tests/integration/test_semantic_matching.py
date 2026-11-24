import json

import numpy as np
import pytest

from careermatch.matching.embeddings import (
    SemanticEncoder,
    build_semantic_job_index,
    rank_semantic_job_index,
)
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.skills import enrich_candidate_skills

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize("kind", ["pdf", "docx"])
@pytest.mark.parametrize(
    "text",
    [
        "Python FastAPI PostgreSQL backend software services",
        "Python ve FastAPI ile backend servisleri geliştirdim. PostgreSQL kullandım.",
    ],
)
def test_offline_mocked_resume_to_semantic_result(
    kind,
    text,
    semantic_backend,
    pdf_factory,
    docx_factory,
    tmp_path,
    monkeypatch,
    caplog,
    capsys,
):
    private = "SYNTHETIC_PRIVATE_SENTINEL synthetic@example.invalid +90 555 000 0000"
    content = (
        pdf_factory(pages=(private + "\n" + text,))
        if kind == "pdf"
        else (docx_factory(paragraphs=(private, text)))
    )
    profile = enrich_candidate_skills(
        create_candidate_profile(parse_resume(content, "synthetic." + kind))
    )
    encoder = SemanticEncoder(backend=semantic_backend)
    _, cases, _ = load_evaluation_fixtures()
    jobs = cases[0].canonical_jobs()
    monkeypatch.chdir(tmp_path)
    index = build_semantic_job_index(encoder, jobs)
    result = rank_semantic_job_index(encoder, profile, index)
    assert result == rank_semantic_job_index(encoder, profile, index)
    assert result[0].job.external_id == "strong"
    converted = result[0].to_ranked_job()
    assert converted.job == result[0].job
    assert converted.semantic_score == converted.final_score
    assert converted.skill_score is converted.experience_score is converted.role_score is None
    assert converted.matched_skills == converted.missing_skills == ()
    assert all(item.job.source_state == "demo" for item in result)
    assert np.isfinite(index.matrix).all()
    serialized = json.dumps([item.model_dump(mode="json") for item in result])
    serialized += converted.model_dump_json() + caplog.text + capsys.readouterr().out
    for value in (
        str(profile.profile_id),
        profile.clean_text,
        "SYNTHETIC_PRIVATE_SENTINEL",
        "synthetic@example.invalid",
        "+90 555",
    ):
        assert value not in serialized
    assert not list(tmp_path.iterdir())
    assert all(
        "example.invalid" not in text and "555" not in text
        for batch in semantic_backend.calls
        for text in batch
    )
