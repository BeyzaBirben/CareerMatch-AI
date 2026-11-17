from typing import BinaryIO

from pydantic import ValidationError

from careermatch.parsing.docx_parser import extract_docx
from careermatch.parsing.exceptions import (
    DocumentParsingError,
    ParseErrorCode,
    ParseWarning,
    ResourceLimitError,
    ResumeParsingError,
    UploadValidationError,
)
from careermatch.parsing.limits import ParsingLimits
from careermatch.parsing.models import ParsedResume
from careermatch.parsing.normalization import normalize_text
from careermatch.parsing.pdf_parser import extract_pdf
from careermatch.parsing.validation import validate_upload
from careermatch.schemas import CandidateProfile, CVFileType


def parse_resume(
    content: bytes | BinaryIO,
    filename: str,
    *,
    mime_type: str | None = None,
    limits: ParsingLimits | None = None,
) -> ParsedResume:
    active_limits = limits if limits is not None else ParsingLimits()
    if not isinstance(active_limits, ParsingLimits):
        raise UploadValidationError(ParseErrorCode.INVALID_LIMITS)
    try:
        upload = validate_upload(content, filename, mime_type=mime_type, limits=active_limits)
        extracted = (
            extract_pdf(upload.content, active_limits)
            if upload.file_type == CVFileType.PDF
            else extract_docx(upload.content, active_limits)
        )
        clean_text = normalize_text(extracted.text)
        if not any(character.isalnum() for character in clean_text):
            raise DocumentParsingError(ParseErrorCode.NO_EXTRACTABLE_TEXT)
        if len(clean_text) > active_limits.max_characters:
            raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
        warnings = [*upload.warnings, *extracted.warnings]
        if sum(character.isalnum() for character in clean_text) < 20:
            warnings.append(ParseWarning.SPARSE_TEXT)
        if "\ufffd" in clean_text:
            warnings.append(ParseWarning.TEXT_ENCODING_ISSUES)
        return ParsedResume(
            clean_text=clean_text,
            file_type=upload.file_type,
            page_count=extracted.page_count,
            page_texts=extracted.page_texts,
            warnings=tuple(dict.fromkeys(warnings)),
            extraction_method=extracted.method,
        )
    except ResumeParsingError:
        raise
    except Exception:
        raise DocumentParsingError(ParseErrorCode.CORRUPTED_DOCUMENT) from None


def create_candidate_profile(parsed: ParsedResume) -> CandidateProfile:
    if not isinstance(parsed, ParsedResume):
        raise UploadValidationError(ParseErrorCode.INVALID_INPUT)
    try:
        validated = ParsedResume.model_validate(parsed)
        return CandidateProfile(
            source_file_type=validated.file_type,
            clean_text=validated.clean_text,
            extraction_warnings=tuple(warning.value for warning in validated.warnings),
        )
    except ValidationError:
        raise DocumentParsingError(ParseErrorCode.CORRUPTED_DOCUMENT) from None
