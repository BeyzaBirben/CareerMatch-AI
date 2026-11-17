from collections.abc import Callable

import pymupdf
import pytest

from careermatch.parsing import (
    ParseErrorCode,
    ParseWarning,
    ParsingLimits,
    ResourceLimitError,
    ResumeParsingError,
    parse_resume,
)
from careermatch.parsing.pdf_parser import ordered_blocks

pytestmark = pytest.mark.usefixtures("offline_network")


def test_single_page_pdf(pdf_factory: Callable[..., bytes]) -> None:
    result = parse_resume(pdf_factory(), "resume.pdf")
    assert "Education" in result.clean_text
    assert "Python" in result.clean_text
    assert result.page_count == 1
    assert result.character_count == len(result.clean_text)


def test_multi_page_order_and_boundaries(pdf_factory: Callable[..., bytes]) -> None:
    result = parse_resume(
        pdf_factory(pages=("First page education", "Second page experience")), "resume.pdf"
    )
    assert result.page_count == 2
    assert len(result.page_texts) == 2
    assert result.clean_text.index("First page") < result.clean_text.index("Second page")
    assert "\n\n" in result.clean_text


def test_turkish_pdf_unicode_and_skill_punctuation(pdf_factory: Callable[..., bytes]) -> None:
    text = "Eğitim\nBilgisayar Mühendisliği\nİı ğşöüç\nPython C++ C# .NET Node.js"
    result = parse_resume(pdf_factory(pages=(text,)), "özgeçmiş.pdf")
    for token in ("Eğitim", "Mühendisliği", "İı", "ğşöüç", "C++", "C#", ".NET", "Node.js"):
        assert token in result.clean_text


def test_blank_pdf_is_not_fabricated_as_text(pdf_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(pdf_factory(pages=("",)), "resume.pdf")
    assert raised.value.code == ParseErrorCode.NO_EXTRACTABLE_TEXT


def test_image_only_pdf_requires_ocr(pdf_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(pdf_factory(image_only=True), "resume.pdf")
    assert raised.value.code == ParseErrorCode.NO_EXTRACTABLE_TEXT
    assert ParseWarning.OCR_REQUIRED in raised.value.warnings


def test_password_protected_pdf(pdf_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(pdf_factory(encrypted=True), "resume.pdf")
    assert raised.value.code == ParseErrorCode.PASSWORD_PROTECTED


def test_truncated_and_corrupted_pdf_fail_safely(pdf_factory: Callable[..., bytes]) -> None:
    for content in (pdf_factory()[:-20], b"%PDF-1.7\nPRIVATE_SENTINEL\n%%EOF"):
        with pytest.raises(ResumeParsingError) as raised:
            parse_resume(content, "resume.pdf")
        assert raised.value.code == ParseErrorCode.CORRUPTED_DOCUMENT
        assert "PRIVATE_SENTINEL" not in str(raised.value)


def test_page_and_text_resource_limits(pdf_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResourceLimitError) as raised:
        parse_resume(
            pdf_factory(pages=("Page one", "Page two")),
            "resume.pdf",
            limits=ParsingLimits(max_pages=1),
        )
    assert raised.value.code == ParseErrorCode.PAGE_LIMIT_EXCEEDED
    with pytest.raises(ResourceLimitError):
        parse_resume(pdf_factory(), "resume.pdf", limits=ParsingLimits(max_characters=10))


def test_partial_page_failure_keeps_other_pages_and_hides_error_text(
    pdf_factory: Callable[..., bytes],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = pymupdf.Page.get_text

    def fail_one_page(self: pymupdf.Page, *args: object, **kwargs: object) -> object:
        if self.number == 1:
            raise ValueError("PRIVATE_SENTINEL private@example.invalid")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(pymupdf.Page, "get_text", fail_one_page)
    result = parse_resume(pdf_factory(pages=("First usable page", "Second page")), "resume.pdf")
    assert result.page_count == 2
    assert result.page_texts[1] == ""
    assert ParseWarning.PARTIAL_TEXT_EXTRACTION in result.warnings
    assert "PRIVATE_SENTINEL" not in repr(result)


def test_blank_page_is_preserved_in_page_metadata(pdf_factory: Callable[..., bytes]) -> None:
    result = parse_resume(pdf_factory(pages=("Synthetic usable CV text", "")), "resume.pdf")
    assert result.page_count == 2
    assert result.page_texts[1] == ""
    assert ParseWarning.NO_TEXT_ON_PAGE in result.warnings


def test_two_column_pdf_uses_conservative_column_order(pdf_factory: Callable[..., bytes]) -> None:
    result = parse_resume(pdf_factory(columns=True), "resume.pdf")
    assert result.clean_text.index("Education") < result.clean_text.index("Technical Skills")
    assert result.clean_text.index("Technical Skills") < result.clean_text.index("Experience")
    assert result.clean_text.index("Experience") < result.clean_text.index("Projects")
    assert ParseWarning.READING_ORDER_HEURISTIC in result.warnings


def test_ambiguous_column_blocks_are_not_aggressively_resorted() -> None:
    blocks = [
        (330, 60, 450, 80, "Right one", 0, 0),
        (50, 60, 200, 80, "Left one", 1, 0),
        (50, 160, 200, 180, "Left two", 2, 0),
        (330, 160, 450, 180, "Right two", 3, 0),
        (50, 110, 500, 130, "Crossing middle section", 4, 0),
    ]
    ordered, warnings = ordered_blocks(blocks, 595)
    assert ordered == blocks
    assert ParseWarning.LAYOUT_NOT_FULLY_SUPPORTED in warnings


def test_pdf_object_limit(pdf_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResourceLimitError):
        parse_resume(pdf_factory(), "resume.pdf", limits=ParsingLimits(max_pdf_objects=1))
