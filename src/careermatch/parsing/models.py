from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Self

from pydantic import (
    Field,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    computed_field,
    model_serializer,
    model_validator,
)
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import DocumentText, PositiveInt
from careermatch.parsing.exceptions import ParseWarning
from careermatch.schemas import CVFileType


class ExtractionMethod(StrEnum):
    PDF_BLOCKS = "pymupdf_blocks"
    DOCX_BODY = "python_docx_body"


@dataclass(frozen=True)
class ValidatedUpload:
    content: bytes = field(repr=False)
    file_type: CVFileType
    warnings: tuple[ParseWarning, ...] = ()


@dataclass(frozen=True)
class Extraction:
    text: str = field(repr=False)
    file_type: CVFileType
    page_count: int | None
    method: ExtractionMethod
    warnings: tuple[ParseWarning, ...] = ()
    page_texts: tuple[str, ...] = field(default=(), repr=False)


class ParsedResume(ContractModel):
    clean_text: DocumentText = Field(min_length=1, repr=False)
    file_type: CVFileType
    page_count: PositiveInt | None = None
    warnings: tuple[ParseWarning, ...] = ()
    extraction_method: ExtractionMethod
    page_texts: tuple[str, ...] = Field(default=(), repr=False)

    @computed_field
    @property
    def character_count(self) -> int:
        return len(self.clean_text)

    @model_validator(mode="after")
    def validate_metadata(self) -> Self:
        pdf = self.file_type == CVFileType.PDF
        if pdf != (self.extraction_method == ExtractionMethod.PDF_BLOCKS):
            raise PydanticCustomError(
                "contract_parser_metadata", "Extraction method and type disagree."
            )
        if pdf and (self.page_count is None or len(self.page_texts) != self.page_count):
            raise PydanticCustomError(
                "contract_parser_metadata", "PDF page metadata is inconsistent."
            )
        if not pdf and (self.page_count is not None or self.page_texts):
            raise PydanticCustomError("contract_parser_metadata", "DOCX pagination is unknown.")
        return self

    def __iter__(self) -> Iterator[tuple[str, Any]]:
        return iter(self.model_dump().items())

    @model_serializer(mode="wrap")
    def serialize_result(
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> dict[str, Any]:
        result = handler(self)
        if isinstance(info.context, dict) and info.context.get("include_sensitive") is True:
            return result
        return {
            name: value
            for name, value in result.items()
            if name not in {"clean_text", "page_texts"}
        }
