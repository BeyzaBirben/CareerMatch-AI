from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import pytest

from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.schemas import CandidateProfile, EvidenceSpan
from careermatch.skills import (
    SkillExtractor,
    confirm_candidate_skills,
    enrich_candidate_skills,
    load_taxonomy,
)

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize("kind", ["pdf", "docx"])
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Technical Skills\nPython, FastAPI, PostgreSQL, Docker",
            {"Python", "FastAPI", "PostgreSQL", "Docker"},
        ),
        (
            "Teknik Beceriler\nJS, Node JS, React Native, C++, C#\nDeneyim\nDocker deneyimim yok.",
            {"JavaScript", "Node.js", "React Native", "C++", "C#"},
        ),
    ],
)
def test_parse_profile_extract_enrich_flow(
    kind: str,
    text: str,
    expected: set[str],
    pdf_factory: Callable[..., bytes],
    docx_factory: Callable[..., bytes],
) -> None:
    content = pdf_factory(pages=(text,)) if kind == "pdf" else docx_factory(paragraphs=(text,))
    parsed = parse_resume(content, "synthetic." + kind)
    profile = create_candidate_profile(parsed)
    engine = SkillExtractor(load_taxonomy())
    result = engine.extract(profile.clean_text)
    enriched = enrich_candidate_skills(profile, extractor=engine)
    assert set(enriched.detected_skills) == expected
    assert enriched.confirmed_skills == ()
    assert enriched.clean_text == profile.clean_text
    assert enriched.profile_id == profile.profile_id
    assert enriched.years_experience is None
    assert enriched.education_summary is None
    assert enriched.language is None
    assert enriched.target_roles == ()
    for mention in result.mentions:
        assert (
            profile.clean_text[mention.evidence.start : mention.evidence.end]
            == mention.matched_expression
        )


def test_enrichment_preserves_all_existing_profile_fields_and_is_idempotent() -> None:
    profile = CandidateProfile(
        profile_id=UUID("00000000-0000-4000-8000-000000000001"),
        source_file_type="pdf",
        clean_text="Skills: Python, Docker",
        confirmed_skills=["JS", "ManualTool"],
        years_experience=3,
        education_summary="Synthetic degree",
        target_roles=["Synthetic backend role"],
        language="tr",
        extraction_warnings=["EXISTING_WARNING"],
        evidence_spans=[EvidenceSpan(field="role", start=0, end=6)],
    )
    enriched = enrich_candidate_skills(profile)
    for name in (
        "profile_id",
        "source_file_type",
        "clean_text",
        "confirmed_skills",
        "years_experience",
        "education_summary",
        "target_roles",
        "language",
    ):
        assert getattr(enriched, name) == getattr(profile, name)
    assert "EXISTING_WARNING" in enriched.extraction_warnings
    assert profile.evidence_spans[0] in enriched.evidence_spans
    assert enrich_candidate_skills(enriched) == enriched
    assert profile.detected_skills == ()


def test_confirmation_is_an_explicit_separate_validated_action() -> None:
    profile = CandidateProfile(source_file_type="docx", clean_text="Skills: Python, Docker")
    enriched = enrich_candidate_skills(profile)
    assert enriched.confirmed_skills == ()
    confirmed = confirm_candidate_skills(enriched, ["JS", "ManualTool", "JS"])
    assert confirmed.confirmed_skills == ("JS", "ManualTool")
    assert confirmed.detected_skills == enriched.detected_skills
    assert confirmed.profile_id == enriched.profile_id
    assert enriched.confirmed_skills == ()


def test_private_text_and_evidence_are_not_logged_or_persisted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = "PRIVATE_SENTINEL private@example.invalid\nSkills: Python, SQL"
    profile = CandidateProfile(source_file_type="pdf", clean_text=text)
    monkeypatch.chdir(tmp_path)
    result = SkillExtractor().extract(text)
    enriched = enrich_candidate_skills(profile)
    assert "PRIVATE_SENTINEL" not in result.model_dump_json()
    assert "matched_expression" not in result.model_dump_json()
    assert "Python" not in enriched.model_dump_json()
    assert "PRIVATE_SENTINEL" not in repr(enriched) + repr(result)
    captured = capsys.readouterr()
    assert "PRIVATE_SENTINEL" not in captured.out + captured.err + caplog.text
    assert not list(tmp_path.iterdir())


def test_job_text_extraction_does_not_assign_required_or_preferred_skills() -> None:
    result = SkillExtractor().extract("Python is required; Docker is optional.")
    assert set(result.detected_skills) == {"Python", "Docker"}
    assert "required_skills" not in type(result).model_fields
    assert "preferred_skills" not in type(result).model_fields
