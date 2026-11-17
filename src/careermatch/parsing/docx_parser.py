import io
from collections.abc import Iterator
from typing import Protocol

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from careermatch.parsing.exceptions import (
    DocumentParsingError,
    ParseErrorCode,
    ResourceLimitError,
    ResumeParsingError,
)
from careermatch.parsing.limits import ParsingLimits
from careermatch.parsing.models import Extraction, ExtractionMethod
from careermatch.schemas import CVFileType


class BlockContainer(Protocol):
    def iter_inner_content(self) -> Iterator[Paragraph | Table]: ...


def extract_docx(data: bytes, limits: ParsingLimits) -> Extraction:
    total_characters = 0
    total_cells = 0
    seen_cells: set[object] = set()

    def checked(value: str) -> str:
        nonlocal total_characters
        total_characters += len(value) + 2
        if total_characters > limits.max_characters:
            raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
        return value

    def read_blocks(container: BlockContainer, depth: int = 0) -> str:
        nonlocal total_cells
        if depth > limits.max_nesting_depth:
            raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
        blocks = []
        for block in container.iter_inner_content():
            if isinstance(block, Paragraph):
                blocks.append(checked(block.text))
            else:
                rows = []
                for row in block.rows:
                    values = []
                    for cell in row.cells:
                        if cell._tc in seen_cells:
                            continue
                        seen_cells.add(cell._tc)
                        total_cells += 1
                        if total_cells > limits.max_table_cells:
                            raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
                        values.append(read_blocks(cell, depth + 1))
                    rows.append(" | ".join(values))
                blocks.append("\n".join(rows))
        return "\n\n".join(blocks)

    try:
        document = Document(io.BytesIO(data))
        text = read_blocks(document)
        return Extraction(text, CVFileType.DOCX, None, ExtractionMethod.DOCX_BODY)
    except ResumeParsingError:
        raise
    except Exception:
        raise DocumentParsingError(ParseErrorCode.CORRUPTED_DOCUMENT) from None
