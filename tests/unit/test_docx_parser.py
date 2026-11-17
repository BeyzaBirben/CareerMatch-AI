import io
from collections.abc import Callable
from zipfile import ZipFile

import pytest

from careermatch.parsing import (
    ParseErrorCode,
    ParseWarning,
    ParsingLimits,
    ResourceLimitError,
    ResumeParsingError,
    parse_resume,
)

pytestmark = pytest.mark.usefixtures("offline_network")


def test_english_docx_paragraphs_and_order(docx_factory: Callable[..., bytes]) -> None:
    result = parse_resume(docx_factory(), "resume.docx")
    assert result.file_type == "docx"
    assert result.page_count is None
    assert result.clean_text.index("Education") < result.clean_text.index("Technical Skills")
    assert "\n\n" in result.clean_text
    assert result.character_count == len(result.clean_text)


def test_turkish_docx_and_punctuation(docx_factory: Callable[..., bytes]) -> None:
    result = parse_resume(
        docx_factory(
            paragraphs=(
                "Eğitim",
                "Bilgisayar Mühendisliği",
                "İı ğşöüç",
                "C++ C# .NET Node.js ASP.NET",
            )
        ),
        "özgeçmiş.docx",
    )
    for value in ("Eğitim", "Mühendisliği", "İı ğşöüç", "C++", "C#", ".NET", "Node.js", "ASP.NET"):
        assert value in result.clean_text


def test_tables_are_read_between_surrounding_paragraphs(
    docx_factory: Callable[..., bytes],
) -> None:
    result = parse_resume(docx_factory(table=True), "resume.docx")
    assert "Skills | Python, SQL, Docker" in result.clean_text
    assert "Education | Computer Engineering" in result.clean_text
    assert result.clean_text.index("Before table") < result.clean_text.index("Skills |")
    assert result.clean_text.index("Skills |") < result.clean_text.index("After table")


def test_nested_tables_and_merged_cells(
    docx_factory: Callable[..., bytes],
) -> None:
    result = parse_resume(docx_factory(nested=True, merged=True), "resume.docx")
    assert "Nested synthetic content" in result.clean_text
    assert result.clean_text.count("Merged synthetic cell") == 1


def test_empty_docx_has_no_fabricated_text(docx_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(docx_factory(paragraphs=()), "resume.docx")
    assert raised.value.code == ParseErrorCode.NO_EXTRACTABLE_TEXT


def test_corrupted_main_xml_is_safe(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
) -> None:
    data = rewrite_docx(
        docx_factory(),
        replacements={
            "word/document.xml": b"<PRIVATE_SENTINEL not-well-formed",
        },
    )
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(data, "resume.docx")
    assert raised.value.code == ParseErrorCode.CORRUPTED_DOCUMENT
    assert "PRIVATE_SENTINEL" not in str(raised.value)


def test_external_relationships_are_not_fetched(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
) -> None:
    content = docx_factory()
    with ZipFile(io.BytesIO(content)) as archive:
        xml = archive.read("word/_rels/document.xml.rels")
    external = (
        b'<Relationship Id="synthetic-external" '
        b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
        b'Target="https://example.invalid/private" TargetMode="External"/>'
    )
    xml = xml.replace(b"</Relationships>", external + b"</Relationships>")
    data = rewrite_docx(content, replacements={"word/_rels/document.xml.rels": xml})
    result = parse_resume(data, "resume.docx")
    assert ParseWarning.EXTERNAL_RESOURCES_IGNORED in result.warnings
    assert "example.invalid" not in result.clean_text


def test_oversized_text_and_table_counts_are_rejected(docx_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResourceLimitError):
        parse_resume(docx_factory(), "resume.docx", limits=ParsingLimits(max_characters=10))
    with pytest.raises(ResourceLimitError):
        parse_resume(
            docx_factory(table=True), "resume.docx", limits=ParsingLimits(max_table_cells=1)
        )


def test_huge_grid_span_is_rejected_before_word_loading(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from careermatch.parsing import docx_parser

    data = docx_factory(table=True)
    with ZipFile(io.BytesIO(data)) as archive:
        xml = archive.read("word/document.xml")
    xml = xml.replace(b"<w:tcPr>", b'<w:tcPr><w:gridSpan w:val="100000000"/>', 1)
    data = rewrite_docx(data, replacements={"word/document.xml": xml})

    def forbidden(*args: object) -> None:
        raise AssertionError("Word loading must not run.")

    monkeypatch.setattr(docx_parser, "Document", forbidden)
    with pytest.raises(ResourceLimitError):
        parse_resume(data, "resume.docx")


def test_ignored_header_content_emits_layout_warning(docx_factory: Callable[..., bytes]) -> None:
    result = parse_resume(docx_factory(header=True), "resume.docx")
    assert ParseWarning.LAYOUT_NOT_FULLY_SUPPORTED in result.warnings


def test_nested_table_depth_is_bounded(docx_factory: Callable[..., bytes]) -> None:
    with pytest.raises(ResourceLimitError):
        parse_resume(
            docx_factory(nested=True), "resume.docx", limits=ParsingLimits(max_nesting_depth=1)
        )


def test_encrypted_zip_flag_is_rejected(docx_factory: Callable[..., bytes]) -> None:
    data = bytearray(docx_factory())
    for signature, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        index = 0
        while True:
            index = data.find(signature, index)
            if index < 0:
                break
            data[index + offset] |= 1
            index += 4
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(bytes(data), "resume.docx")
    assert raised.value.code == ParseErrorCode.PASSWORD_PROTECTED
