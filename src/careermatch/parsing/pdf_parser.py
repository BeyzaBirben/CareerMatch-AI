from collections.abc import Iterator
from contextlib import contextmanager
from threading import RLock
from typing import Any

import pymupdf

from careermatch.parsing.exceptions import (
    DocumentParsingError,
    ParseErrorCode,
    ParseWarning,
    ResourceLimitError,
    ResumeParsingError,
)
from careermatch.parsing.limits import ParsingLimits
from careermatch.parsing.models import Extraction, ExtractionMethod
from careermatch.parsing.normalization import normalize_text
from careermatch.schemas import CVFileType

PDF_LOCK = RLock()


@contextmanager
def quiet_pdf_errors() -> Iterator[None]:
    with PDF_LOCK:
        previous_errors = pymupdf.TOOLS.mupdf_display_errors()
        previous_warnings = pymupdf.TOOLS.mupdf_display_warnings()
        pymupdf.TOOLS.mupdf_display_errors(False)
        pymupdf.TOOLS.mupdf_display_warnings(False)
        try:
            yield
        finally:
            pymupdf.TOOLS.reset_mupdf_warnings()
            pymupdf.TOOLS.mupdf_display_errors(previous_errors)
            pymupdf.TOOLS.mupdf_display_warnings(previous_warnings)


def ordered_blocks(
    blocks: list[tuple[Any, ...]], width: float
) -> tuple[list[tuple[Any, ...]], tuple[ParseWarning, ...]]:
    text_blocks = [block for block in blocks if block[6] == 0 and str(block[4]).strip()]
    middle = width / 2
    left = [block for block in text_blocks if block[2] < middle - 5]
    right = [block for block in text_blocks if block[0] > middle + 5]
    cross = [block for block in text_blocks if block not in left and block not in right]
    if len(left) >= 2 and len(right) >= 2:
        top = min(block[1] for block in left + right)
        bottom = max(block[3] for block in left + right)
        overlap = min(max(block[3] for block in left), max(block[3] for block in right)) - max(
            min(block[1] for block in left), min(block[1] for block in right)
        )
        before = [block for block in cross if block[3] <= top]
        after = [block for block in cross if block[1] >= bottom]
        if overlap > 0 and len(before) + len(after) == len(cross):

            def order(block: tuple[Any, ...]) -> tuple[float, float]:
                return block[1], block[0]

            return (
                sorted(before, key=order)
                + sorted(left, key=order)
                + sorted(right, key=order)
                + sorted(after, key=order),
                (ParseWarning.READING_ORDER_HEURISTIC,),
            )
        return text_blocks, (ParseWarning.LAYOUT_NOT_FULLY_SUPPORTED,)
    return sorted(text_blocks, key=lambda block: (block[1], block[0])), ()


def extract_pdf(data: bytes, limits: ParsingLimits) -> Extraction:
    warnings: list[ParseWarning] = []
    page_texts = []
    total_characters = 0
    failed_pages = 0
    image_only_pages = 0
    try:
        with quiet_pdf_errors(), pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass or document.is_encrypted:
                raise DocumentParsingError(ParseErrorCode.PASSWORD_PROTECTED)
            if document.page_count > limits.max_pages:
                raise ResourceLimitError(ParseErrorCode.PAGE_LIMIT_EXCEEDED)
            if document.xref_length() > limits.max_pdf_objects:
                raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
            if document.page_count < 1:
                raise DocumentParsingError(ParseErrorCode.NO_EXTRACTABLE_TEXT)
            if document.is_repaired:
                warnings.append(ParseWarning.PDF_REPAIRED)
            if document.embfile_count():
                warnings.append(ParseWarning.EMBEDDED_CONTENT_IGNORED)
            for index in range(document.page_count):
                try:
                    page = document.load_page(index)
                    flags = pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES
                    blocks = page.get_text("blocks", sort=False, flags=flags)
                    if len(blocks) > limits.max_blocks_per_page:
                        raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
                    ordered, layout_warnings = ordered_blocks(blocks, page.rect.width)
                    warnings.extend(layout_warnings)
                    raw = "\n\n".join(str(block[4]) for block in ordered)
                    total_characters += len(raw)
                    if total_characters > limits.max_characters:
                        raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
                    normalized = normalize_text(raw)
                    if not any(char.isalnum() for char in normalized):
                        normalized = ""
                        warnings.append(ParseWarning.NO_TEXT_ON_PAGE)
                        if page.get_images():
                            image_only_pages += 1
                            warnings.append(ParseWarning.OCR_REQUIRED)
                    page_texts.append(normalized)
                except ResumeParsingError:
                    raise
                except Exception:
                    failed_pages += 1
                    page_texts.append("")
                    warnings.append(ParseWarning.PARTIAL_TEXT_EXTRACTION)
            joined = "\n\n".join(text for text in page_texts if text)
            if not joined:
                if failed_pages:
                    raise DocumentParsingError(ParseErrorCode.CORRUPTED_DOCUMENT)
                hints = (ParseWarning.OCR_REQUIRED,) if image_only_pages else ()
                raise DocumentParsingError(ParseErrorCode.NO_EXTRACTABLE_TEXT, warnings=hints)
            if any(not text for text in page_texts):
                warnings.append(ParseWarning.PARTIAL_TEXT_EXTRACTION)
            return Extraction(
                joined,
                CVFileType.PDF,
                document.page_count,
                ExtractionMethod.PDF_BLOCKS,
                tuple(dict.fromkeys(warnings)),
                tuple(page_texts),
            )
    except ResumeParsingError:
        raise
    except Exception:
        raise DocumentParsingError(ParseErrorCode.CORRUPTED_DOCUMENT) from None
