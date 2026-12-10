from collections.abc import Callable
from pathlib import Path

import pytest

from careermatch.parsing import (
    ParseErrorCode,
    ParseWarning,
    ResumeParsingError,
    create_candidate_profile,
    parse_resume,
)

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize("kind", ["pdf", "docx"])
def test_parser_to_candidate_profile_uses_only_extracted_information(
    kind: str,
    pdf_factory: Callable[..., bytes],
    docx_factory: Callable[..., bytes],
) -> None:
    content = pdf_factory() if kind == "pdf" else docx_factory()
    parsed = parse_resume(content, "resume." + kind)
    candidate = create_candidate_profile(parsed)
    assert candidate.clean_text == parsed.clean_text
    assert candidate.source_file_type == kind
    assert candidate.detected_skills == ()
    assert candidate.confirmed_skills == ()
    assert candidate.target_roles == ()
    assert candidate.years_experience is None
    assert candidate.education_summary is None
    assert candidate.language is None
    assert candidate.evidence_spans is None
    assert candidate.extraction_warnings == tuple(value.value for value in parsed.warnings)


def test_partial_extraction_warnings_transfer_to_profile(pdf_factory: Callable[..., bytes]) -> None:
    parsed = parse_resume(pdf_factory(pages=("Synthetic usable text", "")), "resume.pdf")
    candidate = create_candidate_profile(parsed)
    assert ParseWarning.PARTIAL_TEXT_EXTRACTION.value in candidate.extraction_warnings


@pytest.mark.parametrize("kind", ["pdf", "docx"])
def test_processing_does_not_log_or_persist_sensitive_content(
    kind: str,
    pdf_factory: Callable[..., bytes],
    docx_factory: Callable[..., bytes],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    private = "PRIVATE_SENTINEL synthetic-person@example.invalid"
    content = (
        pdf_factory(pages=(private,)) if kind == "pdf" else docx_factory(paragraphs=(private,))
    )
    monkeypatch.chdir(tmp_path)
    parsed = parse_resume(content, "synthetic." + kind)
    candidate = create_candidate_profile(parsed)
    assert private in candidate.clean_text
    assert private not in repr(candidate)
    assert private not in candidate.model_dump_json()
    assert private not in repr(parsed)
    assert private not in parsed.model_dump_json()
    assert private not in repr(dict(parsed))
    captured = capsys.readouterr()
    assert "PRIVATE_SENTINEL" not in captured.out + captured.err + caplog.text
    assert not list(tmp_path.iterdir())


def test_native_pdf_errors_are_not_printed_and_settings_are_restored(
    capsys: pytest.CaptureFixture[str],
) -> None:
    import pymupdf

    errors = pymupdf.TOOLS.mupdf_display_errors()
    warnings = pymupdf.TOOLS.mupdf_display_warnings()
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(b"%PDF-1.7\nPRIVATE_SENTINEL\n%%EOF", "resume.pdf")
    assert raised.value.code == ParseErrorCode.CORRUPTED_DOCUMENT
    captured = capsys.readouterr()
    assert "PRIVATE_SENTINEL" not in captured.out + captured.err
    assert pymupdf.TOOLS.mupdf_display_errors() == errors
    assert pymupdf.TOOLS.mupdf_display_warnings() == warnings


def test_raw_file_bytes_are_not_kept_in_parsing_results(pdf_factory: Callable[..., bytes]) -> None:
    data = pdf_factory()
    parsed = parse_resume(data, "resume.pdf")
    assert "content" not in type(parsed).model_fields
    assert "filename" not in type(parsed).model_fields
    assert not any(isinstance(value, bytes) for value in vars(parsed).values())


@pytest.mark.parametrize("kind", ["pdf", "docx"])
def test_operator_limit_exact_and_over(kind, pdf_factory, docx_factory, monkeypatch):
    from io import BytesIO
    from zipfile import ZipFile

    from careermatch.parsing import ParsingLimits
    from careermatch.services import CandidateService

    limit = 1024 * 1024
    monkeypatch.setenv("CAREERMATCH_UPLOAD_LIMIT_MB", "1")
    filename = "synthetic." + kind
    if kind == "pdf":
        source = pdf_factory()
        start = source.rindex(b"startxref")
        content = source[:start] + b" " * (limit - len(source)) + source[start:]
    else:
        source = docx_factory()

        def padded(size):
            buffer = BytesIO(source)
            with ZipFile(buffer, "a") as archive:
                archive.writestr("padding.bin", bytes(size))
            return buffer.getvalue()

        content = padded(limit - len(padded(0)))
    assert len(content) == limit
    assert parse_resume(BytesIO(content), filename).clean_text
    service = CandidateService()
    assert service.analyze_resume(content, filename).status == "ready"
    monkeypatch.setattr(
        "careermatch.parsing.service.extract_" + kind,
        lambda *_: pytest.fail("Oversized upload reached document extraction"),
    )
    with pytest.raises(ResumeParsingError) as error:
        limits = ParsingLimits(max_upload_bytes=limit * 2)
        parse_resume(BytesIO(content + b" "), filename, limits=limits)
    assert error.value.code == ParseErrorCode.FILE_TOO_LARGE
    rejected = service.analyze_resume(content + b" ", filename)
    assert rejected.profile is None and rejected.warnings == ("FILE_TOO_LARGE",)
