from enum import StrEnum


class ParseErrorCode(StrEnum):
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    INVALID_FILENAME = "INVALID_FILENAME"
    INVALID_INPUT = "INVALID_INPUT"
    INVALID_LIMITS = "INVALID_LIMITS"
    INPUT_READ_ERROR = "INPUT_READ_ERROR"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    EMPTY_FILE = "EMPTY_FILE"
    FILE_FORMAT_MISMATCH = "FILE_FORMAT_MISMATCH"
    CORRUPTED_DOCUMENT = "CORRUPTED_DOCUMENT"
    PASSWORD_PROTECTED = "PASSWORD_PROTECTED"
    ENCRYPTED_OR_LEGACY_DOCUMENT = "ENCRYPTED_OR_LEGACY_DOCUMENT"
    NO_EXTRACTABLE_TEXT = "NO_EXTRACTABLE_TEXT"
    PAGE_LIMIT_EXCEEDED = "PAGE_LIMIT_EXCEEDED"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    UNSAFE_ARCHIVE = "UNSAFE_ARCHIVE"


class ParseWarning(StrEnum):
    OCR_REQUIRED = "OCR_REQUIRED"
    NO_TEXT_ON_PAGE = "NO_TEXT_ON_PAGE"
    PARTIAL_TEXT_EXTRACTION = "PARTIAL_TEXT_EXTRACTION"
    READING_ORDER_HEURISTIC = "READING_ORDER_HEURISTIC"
    LAYOUT_NOT_FULLY_SUPPORTED = "LAYOUT_NOT_FULLY_SUPPORTED"
    PDF_REPAIRED = "PDF_REPAIRED"
    EMBEDDED_CONTENT_IGNORED = "EMBEDDED_CONTENT_IGNORED"
    EXTERNAL_RESOURCES_IGNORED = "EXTERNAL_RESOURCES_IGNORED"
    SPARSE_TEXT = "SPARSE_TEXT"
    TEXT_ENCODING_ISSUES = "TEXT_ENCODING_ISSUES"


MESSAGES = {
    ParseErrorCode.UNSUPPORTED_FILE_TYPE: "Only PDF and DOCX documents are supported.",
    ParseErrorCode.INVALID_FILENAME: "Use a plain PDF or DOCX filename without paths.",
    ParseErrorCode.INVALID_INPUT: "Provide document bytes or a binary stream.",
    ParseErrorCode.INVALID_LIMITS: "Parser limits are outside their supported bounds.",
    ParseErrorCode.INPUT_READ_ERROR: "The document stream could not be read safely.",
    ParseErrorCode.FILE_TOO_LARGE: "The upload exceeds the configured size limit.",
    ParseErrorCode.EMPTY_FILE: "The uploaded document is empty.",
    ParseErrorCode.FILE_FORMAT_MISMATCH: "Filename, MIME type and format do not agree.",
    ParseErrorCode.CORRUPTED_DOCUMENT: "The document is corrupted or cannot be parsed.",
    ParseErrorCode.PASSWORD_PROTECTED: "Password-protected documents are not supported.",
    ParseErrorCode.ENCRYPTED_OR_LEGACY_DOCUMENT: "Encrypted or legacy Word is unsupported.",
    ParseErrorCode.NO_EXTRACTABLE_TEXT: "No usable text could be extracted from the document.",
    ParseErrorCode.PAGE_LIMIT_EXCEEDED: "The PDF exceeds the configured page limit.",
    ParseErrorCode.RESOURCE_LIMIT_EXCEEDED: "The document exceeds a parser resource limit.",
    ParseErrorCode.UNSAFE_ARCHIVE: "The DOCX package contains unsupported or unsafe structures.",
}


class ResumeParsingError(ValueError):
    def __init__(self, code: ParseErrorCode, *, warnings: tuple[ParseWarning, ...] = ()) -> None:
        self.code = ParseErrorCode(code)
        self.warnings = tuple(ParseWarning(value) for value in warnings)
        super().__init__(MESSAGES[self.code])

    def to_public_dict(self) -> dict[str, str | list[str]]:
        return {
            "code": self.code.value,
            "message": MESSAGES[self.code],
            "warnings": [value.value for value in self.warnings],
        }


class UploadValidationError(ResumeParsingError):
    pass


class DocumentParsingError(ResumeParsingError):
    pass


class ResourceLimitError(ResumeParsingError):
    pass
