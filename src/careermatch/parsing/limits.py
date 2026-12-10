import math
from dataclasses import dataclass, fields

from careermatch.config import DEFAULT_UPLOAD_MIB, MAX_PARSER_UPLOAD_MIB
from careermatch.parsing.exceptions import ParseErrorCode, UploadValidationError

MIB = 1024 * 1024


@dataclass(frozen=True)
class ParsingLimits:
    max_upload_bytes: int = DEFAULT_UPLOAD_MIB * MIB
    max_pages: int = 30
    max_characters: int = 200_000
    max_pdf_objects: int = 20_000
    max_blocks_per_page: int = 2_000
    max_archive_entries: int = 256
    max_uncompressed_bytes: int = 20 * MIB
    max_entry_bytes: int = 8 * MIB
    max_compression_ratio: float = 100.0
    max_xml_nodes: int = 200_000
    max_table_cells: int = 5_000
    max_nesting_depth: int = 12

    def __post_init__(self) -> None:
        upper_bounds = {
            "max_upload_bytes": MAX_PARSER_UPLOAD_MIB * MIB,
            "max_pages": 100,
            "max_characters": 2_000_000,
            "max_pdf_objects": 100_000,
            "max_blocks_per_page": 10_000,
            "max_archive_entries": 2_048,
            "max_uncompressed_bytes": 100 * MIB,
            "max_entry_bytes": 20 * MIB,
            "max_xml_nodes": 1_000_000,
            "max_table_cells": 50_000,
            "max_nesting_depth": 32,
        }
        for field in fields(self):
            value = getattr(self, field.name)
            if field.name == "max_compression_ratio":
                if (
                    type(value) not in (int, float)
                    or not math.isfinite(value)
                    or not 1 <= value <= 1000
                ):
                    raise UploadValidationError(ParseErrorCode.INVALID_LIMITS)
            elif type(value) is not int or not 1 <= value <= upper_bounds[field.name]:
                raise UploadValidationError(ParseErrorCode.INVALID_LIMITS)
