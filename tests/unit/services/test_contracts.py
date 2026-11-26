import pytest

from careermatch.services import CandidateService, RecommendationConfig, RecommendationOptions


@pytest.mark.parametrize("value", [0, 51, True, "10", -1])
def test_result_bounds(value):
    with pytest.raises(ValueError):
        RecommendationOptions(top_k=value)


@pytest.mark.parametrize(
    "settings",
    [{"pool_budget": 501}, {"pool_budget": True}, {"model_directory": "."}, {"provider_url": "x"}],
)
def test_config_limits(settings):
    with pytest.raises(ValueError):
        RecommendationConfig(**settings)


@pytest.mark.parametrize("mode", ["force", "live", True])
def test_sync_requires_explicit_mode(mode):
    with pytest.raises(ValueError):
        RecommendationOptions(mode=mode)


def test_candidate_review(pdf_factory):
    analysis = CandidateService().analyze_resume(pdf_factory(), "synthetic.pdf")
    assert analysis.status == "ready"
    assert analysis.profile.confirmed_skills == ()
    assert analysis.profile.target_roles == ()
    assert analysis.suggested_roles
    assert {"Python", "SQL"} <= set(analysis.extraction.detected_skills)
    for value in (analysis.model_dump_json(), repr(analysis), str(dict(analysis))):
        assert str(analysis.profile.profile_id) not in value
        assert "Computer Engineering" not in value


@pytest.mark.parametrize("kind", ["encrypted", "blank", "unsupported", "empty"])
def test_safe_failure(pdf_factory, kind):
    payload = pdf_factory(
        encrypted=kind == "encrypted", pages=("",) if kind == "blank" else ("CV",)
    )
    result = CandidateService().analyze_resume(
        b"" if kind == "empty" else payload, "private.exe" if kind == "unsupported" else "p.pdf"
    )
    assert result.status in ("invalid_resume", "insufficient_resume_text")
    assert result.profile is None and result.warnings
    assert "private" not in result.model_dump_json()
