import io
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from careermatch.parsing import (
    ParseErrorCode,
    ParsingLimits,
    ResourceLimitError,
    ResumeParsingError,
    parse_resume,
)
from careermatch.parsing.validation import DOCX_MIME, validate_upload

pytestmark = pytest.mark.usefixtures("offline_network")
PRIVATE = "PRIVATE_SENTINEL fixture@example.invalid"


def test_valid_extensions_and_mime_types(
    pdf_factory: Callable[..., bytes],
    docx_factory: Callable[..., bytes],
) -> None:
    assert (
        validate_upload(pdf_factory(), "özgeçmiş.PDF", mime_type="application/pdf").file_type
        == "pdf"
    )
    assert validate_upload(docx_factory(), "resume.docx", mime_type=DOCX_MIME).file_type == "docx"
    assert validate_upload(pdf_factory(), "resume.pdf", mime_type="application/octet-stream")
    assert validate_upload(pdf_factory(), "resume.pdf", mime_type="application/pdf; charset=binary")


@pytest.mark.parametrize(
    "filename",
    [
        "../resume.pdf",
        "C:\\private\\resume.pdf",
        "resume\x00.pdf",
        "resume\u202e.pdf",
        "https://example.invalid/resume.pdf",
        "private|resume.pdf",
    ],
)
def test_untrusted_filenames_are_rejected(filename: str) -> None:
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(b"not-read", filename)
    assert raised.value.code == ParseErrorCode.INVALID_FILENAME
    assert filename not in str(raised.value)


@pytest.mark.parametrize("filename", ["resume.docm", "resume.exe", "resume.txt", ".pdf"])
def test_unsupported_extensions_are_rejected(filename: str) -> None:
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(b"not-read", filename)
    assert raised.value.code == ParseErrorCode.UNSUPPORTED_FILE_TYPE


def test_empty_and_oversized_files() -> None:
    with pytest.raises(ResumeParsingError) as empty:
        parse_resume(b"", "resume.pdf")
    assert empty.value.code == ParseErrorCode.EMPTY_FILE
    with pytest.raises(ResourceLimitError) as oversized:
        parse_resume(b"x" * (5 * 1024 * 1024 + 1), "resume.pdf")
    assert oversized.value.code == ParseErrorCode.FILE_TOO_LARGE


def test_format_and_mime_conflicts(
    pdf_factory: Callable[..., bytes],
    docx_factory: Callable[..., bytes],
) -> None:
    for content, name, mime in (
        (pdf_factory(), "resume.docx", None),
        (docx_factory(), "resume.pdf", None),
        (b"not a PDF " + PRIVATE.encode(), "resume.pdf", None),
        (pdf_factory(), "resume.pdf", "text/plain"),
    ):
        with pytest.raises(ResumeParsingError) as raised:
            parse_resume(content, name, mime_type=mime)
        assert raised.value.code == ParseErrorCode.FILE_FORMAT_MISMATCH
        assert PRIVATE not in str(raised.value)


def test_binary_stream_is_bounded_and_cursor_is_restored(
    pdf_factory: Callable[..., bytes],
) -> None:
    content = pdf_factory()
    stream = io.BytesIO(content)
    stream.seek(10)
    result = parse_resume(stream, "resume.pdf")
    assert result.file_type == "pdf"
    assert stream.tell() == 10
    assert not stream.closed
    with pytest.raises(ResourceLimitError):
        parse_resume(io.BytesIO(content), "resume.pdf", limits=ParsingLimits(max_upload_bytes=10))


def test_nonseekable_stream_and_short_reads(pdf_factory: Callable[..., bytes]) -> None:
    stream = io.BytesIO(pdf_factory())

    class ShortStream:
        def read(self, size: int) -> bytes:
            return stream.read(min(size, 7))

    assert parse_resume(ShortStream(), "resume.pdf").clean_text


def test_text_stream_url_and_failing_input_are_safe() -> None:
    class BrokenStream:
        def read(self, size: int) -> bytes:
            raise OSError(PRIVATE)

    for content in (io.StringIO(PRIVATE), "https://example.invalid/resume.pdf", BrokenStream()):
        with pytest.raises(ResumeParsingError) as raised:
            parse_resume(content, "resume.pdf")
        assert PRIVATE not in str(raised.value)
        assert PRIVATE not in repr(raised.value.to_public_dict())


@pytest.mark.parametrize(
    "options",
    [
        {"max_upload_bytes": 0},
        {"max_pages": -1},
        {"max_pages": 101},
        {"max_upload_bytes": True},
        {"max_compression_ratio": float("nan")},
        {"max_compression_ratio": 0},
        {"max_nesting_depth": 100},
    ],
)
def test_resource_limits_are_safely_configurable(options: dict[str, Any]) -> None:
    with pytest.raises(ResumeParsingError) as raised:
        ParsingLimits(**options)
    assert raised.value.code == ParseErrorCode.INVALID_LIMITS


def test_invalid_zip_and_missing_word_structures() -> None:
    payload = io.BytesIO()
    with ZipFile(payload, "w", ZIP_DEFLATED) as archive:
        archive.writestr("not-word.txt", "synthetic")
    for data in (b"PK\x03\x04" + PRIVATE.encode(), payload.getvalue()):
        with pytest.raises(ResumeParsingError) as raised:
            parse_resume(data, "resume.docx")
        assert raised.value.code == ParseErrorCode.CORRUPTED_DOCUMENT


@pytest.mark.parametrize(
    "options",
    [
        {"max_archive_entries": 1},
        {"max_uncompressed_bytes": 100},
        {"max_entry_bytes": 100},
        {"max_compression_ratio": 1},
        {"max_xml_nodes": 10},
    ],
)
def test_zip_resource_bounds(
    docx_factory: Callable[..., bytes],
    options: dict[str, Any],
) -> None:
    with pytest.raises(ResourceLimitError):
        parse_resume(docx_factory(), "resume.docx", limits=ParsingLimits(**options))


def test_suspicious_compression_ratio_is_rejected(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
) -> None:
    data = rewrite_docx(docx_factory(), additions={"word/bomb.txt": b"A" * 100_000})
    with pytest.raises(ResourceLimitError):
        parse_resume(data, "resume.docx")


@pytest.mark.parametrize("entry", ["../escape.xml", "/escape.xml", "word\\escape.xml"])
def test_archive_paths_are_rejected_without_extracting(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
    entry: str,
    tmp_path: Path,
) -> None:
    data = rewrite_docx(docx_factory(), additions={entry: b"<test/>"})
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(data, "resume.docx")
    assert raised.value.code == ParseErrorCode.UNSAFE_ARCHIVE
    assert not list(tmp_path.iterdir())


def test_duplicate_archive_entries_are_rejected(
    docx_factory: Callable[..., bytes],
) -> None:
    buffer = io.BytesIO(docx_factory())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with ZipFile(buffer, "a") as archive:
            archive.writestr("word/document.xml", "<private/>")
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(buffer.getvalue(), "resume.docx")
    assert raised.value.code == ParseErrorCode.UNSAFE_ARCHIVE


def test_macro_payload_is_rejected_even_under_docx_extension(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
) -> None:
    data = rewrite_docx(docx_factory(), additions={"word/vbaProject.bin": b"synthetic macro"})
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(data, "resume.docx")
    assert raised.value.code == ParseErrorCode.UNSUPPORTED_FILE_TYPE


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_dtd_and_external_entities_are_rejected_without_network(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
    encoding: str,
) -> None:
    xml = (
        f'<?xml version="1.0" encoding="{encoding}"?>'
        '<!DOCTYPE document [<!ENTITY private SYSTEM "https://example.invalid/private">]>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>&private;</w:t></w:r></w:p></w:body></w:document>"
    )
    data = rewrite_docx(docx_factory(), replacements={"word/document.xml": xml.encode(encoding)})
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(data, "resume.docx")
    assert raised.value.code == ParseErrorCode.UNSAFE_ARCHIVE


def test_ole_encrypted_or_legacy_word_container_is_explicitly_unsupported() -> None:
    data = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"synthetic only"
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(data, "resume.docx")
    assert raised.value.code == ParseErrorCode.ENCRYPTED_OR_LEGACY_DOCUMENT


def test_original_zip_names_with_null_characters_are_rejected(
    docx_factory: Callable[..., bytes],
    rewrite_docx: Callable[..., bytes],
) -> None:
    data = rewrite_docx(docx_factory(), additions={"word/privateX.xml": b"<test/>"})
    data = data.replace(b"word/privateX.xml", b"word/private\x00.xml")
    with pytest.raises(ResumeParsingError) as raised:
        parse_resume(data, "resume.docx")
    assert raised.value.code == ParseErrorCode.UNSAFE_ARCHIVE


def test_explicit_library_limit_with_no_operator_override(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CAREERMATCH_UPLOAD_LIMIT_MB", raising=False)
    content = b"%PDF-" + bytes(5 * 1024 * 1024) + b"%%EOF"
    with pytest.raises(ResourceLimitError):
        validate_upload(content, "sample.pdf")
    limits = ParsingLimits(max_upload_bytes=len(content))
    assert validate_upload(content, "sample.pdf", limits=limits).content == content
    monkeypatch.setenv("CAREERMATCH_UPLOAD_LIMIT_MB", "1")
    with pytest.raises(ResourceLimitError):
        validate_upload(content, "sample.pdf", limits=limits)
