import io
import stat
import unicodedata
from pathlib import PurePosixPath
from typing import BinaryIO
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from lxml import etree
from pydantic import ValidationError

from careermatch.config import Settings
from careermatch.parsing.exceptions import (
    ParseErrorCode,
    ParseWarning,
    ResourceLimitError,
    ResumeParsingError,
    UploadValidationError,
)
from careermatch.parsing.limits import MIB, ParsingLimits
from careermatch.parsing.models import ValidatedUpload
from careermatch.schemas import CVFileType

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
WORD_NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MAIN_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def word_tag(name: str) -> str:
    return "{" + WORD_NAMESPACE + "}" + name


def validate_filename(filename: str) -> CVFileType:
    if not isinstance(filename, str) or not filename.strip() or len(filename) > 255:
        raise UploadValidationError(ParseErrorCode.INVALID_FILENAME)
    if any(
        character in '/\\:<>|?*"' or unicodedata.category(character).startswith("C")
        for character in filename
    ):
        raise UploadValidationError(ParseErrorCode.INVALID_FILENAME)
    extension = PurePosixPath(filename.strip()).suffix.lower()
    if extension not in (".pdf", ".docx"):
        raise UploadValidationError(ParseErrorCode.UNSUPPORTED_FILE_TYPE)
    return CVFileType(extension[1:])


def read_upload(content: bytes | BinaryIO, limits: ParsingLimits) -> bytes:
    try:
        settings = Settings()
    except ValidationError:
        raise UploadValidationError(ParseErrorCode.INVALID_LIMITS) from None
    maximum = limits.max_upload_bytes
    if "upload_limit_mb" in settings.model_fields_set:
        maximum = min(maximum, settings.effective_upload_mib * MIB)
    if isinstance(content, (bytes, bytearray, memoryview)):
        content_size = content.nbytes if isinstance(content, memoryview) else len(content)
        if content_size > maximum:
            raise ResourceLimitError(ParseErrorCode.FILE_TOO_LARGE)
        result = bytes(content)
    elif callable(getattr(content, "read", None)):
        position = None
        try:
            try:
                position = content.tell()
                content.seek(0)
            except (AttributeError, OSError, ValueError):
                position = None
            chunks = []
            remaining = maximum + 1
            while remaining:
                chunk = content.read(min(64 * 1024, remaining))
                if not isinstance(chunk, bytes):
                    raise UploadValidationError(ParseErrorCode.INVALID_INPUT)
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
                if remaining < 0:
                    raise ResourceLimitError(ParseErrorCode.FILE_TOO_LARGE)
            result = b"".join(chunks)
        except ResumeParsingError:
            raise
        except Exception:
            raise UploadValidationError(ParseErrorCode.INPUT_READ_ERROR) from None
        finally:
            if position is not None:
                try:
                    content.seek(position)
                except (AttributeError, OSError, ValueError):
                    pass
    else:
        raise UploadValidationError(ParseErrorCode.INVALID_INPUT)
    if not result:
        raise UploadValidationError(ParseErrorCode.EMPTY_FILE)
    if len(result) > maximum:
        raise ResourceLimitError(ParseErrorCode.FILE_TOO_LARGE)
    return result


def inspect_xml(payload: bytes, limits: ParsingLimits) -> tuple[etree._Element, int]:
    parser = etree.XMLParser(
        resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False
    )
    try:
        root = etree.fromstring(payload, parser=parser)
    except (etree.XMLSyntaxError, ValueError):
        raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT) from None
    if root.getroottree().docinfo.doctype:
        raise UploadValidationError(ParseErrorCode.UNSAFE_ARCHIVE)
    nodes = sum(1 for _ in root.iter())
    if nodes > limits.max_xml_nodes:
        raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
    return root, nodes


def validate_docx_package(data: bytes, limits: ParsingLimits) -> tuple[ParseWarning, ...]:
    warnings: list[ParseWarning] = []
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > limits.max_archive_entries:
                raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
            names = [entry.filename for entry in entries]
            if len(names) != len(set(names)):
                raise UploadValidationError(ParseErrorCode.UNSAFE_ARCHIVE)
            required = {"[Content_Types].xml", "_rels/.rels", "word/document.xml"}
            if not required <= set(names):
                raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT)
            uncompressed = 0
            for entry in entries:
                original_name = entry.orig_filename
                if "\\" in original_name:
                    raise UploadValidationError(ParseErrorCode.UNSAFE_ARCHIVE)
                path = PurePosixPath(original_name)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or "\\" in entry.filename
                    or ":" in entry.filename
                    or stat.S_ISLNK(entry.external_attr >> 16)
                    or any(unicodedata.category(char).startswith("C") for char in original_name)
                ):
                    raise UploadValidationError(ParseErrorCode.UNSAFE_ARCHIVE)
                if entry.flag_bits & 1:
                    raise UploadValidationError(ParseErrorCode.PASSWORD_PROTECTED)
                if entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                    raise UploadValidationError(ParseErrorCode.UNSAFE_ARCHIVE)
                if "vbaproject" in entry.filename.casefold() or entry.filename.lower().endswith(
                    ".docm"
                ):
                    raise UploadValidationError(ParseErrorCode.UNSUPPORTED_FILE_TYPE)
                uncompressed += entry.file_size
                ratio = entry.file_size / max(entry.compress_size, 1)
                if (
                    entry.file_size > limits.max_entry_bytes
                    or uncompressed > limits.max_uncompressed_bytes
                    or ratio > limits.max_compression_ratio
                ):
                    raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
            main_root = None
            root_relationships = None
            content_types = None
            total_nodes = 0
            for entry in entries:
                if entry.is_dir():
                    continue
                with archive.open(entry) as handle:
                    payload = handle.read(limits.max_entry_bytes + 1)
                if len(payload) > limits.max_entry_bytes or len(payload) != entry.file_size:
                    raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
                if entry.filename.lower().endswith((".xml", ".rels")):
                    root, nodes = inspect_xml(payload, limits)
                    total_nodes += nodes
                    if total_nodes > limits.max_xml_nodes:
                        raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
                    if any(
                        node.get("TargetMode", "").casefold() == "external" for node in root.iter()
                    ):
                        warnings.append(ParseWarning.EXTERNAL_RESOURCES_IGNORED)
                    unsupported_tags = {"txbxContent", "ins", "del", "altChunk"}
                    if any(
                        isinstance(node.tag, str)
                        and etree.QName(node).localname in unsupported_tags
                        for node in root.iter()
                    ):
                        warnings.append(ParseWarning.LAYOUT_NOT_FULLY_SUPPORTED)
                    if entry.filename.startswith(("word/header", "word/footer")):
                        if any(node.text for node in root.iter(word_tag("t"))):
                            warnings.append(ParseWarning.LAYOUT_NOT_FULLY_SUPPORTED)
                    if entry.filename == "word/document.xml":
                        main_root = root
                    elif entry.filename == "_rels/.rels":
                        root_relationships = root
                    elif entry.filename == "[Content_Types].xml":
                        content_types = root
                if entry.filename.startswith(("word/embeddings/", "word/activeX/")):
                    warnings.append(ParseWarning.EMBEDDED_CONTENT_IGNORED)
            if main_root is None or root_relationships is None or content_types is None:
                raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT)
            if any(
                "macroenabled" in node.get("ContentType", "").lower()
                for node in content_types.iter()
            ):
                raise UploadValidationError(ParseErrorCode.UNSUPPORTED_FILE_TYPE)
            if not any(
                node.get("PartName") == "/word/document.xml"
                and node.get("ContentType") == MAIN_CONTENT_TYPE
                for node in content_types.iter()
            ):
                raise UploadValidationError(ParseErrorCode.FILE_FORMAT_MISMATCH)
            if main_root.tag != word_tag("document") or main_root.find(word_tag("body")) is None:
                raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT)
            logical_cells = 0
            for row in main_root.iter(word_tag("tr")):
                for cell in row.findall(word_tag("tc")):
                    span = cell.find(word_tag("tcPr") + "/" + word_tag("gridSpan"))
                    try:
                        count = int(span.get(word_tag("val"), "1")) if span is not None else 1
                    except (ValueError, OverflowError):
                        raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT) from None
                    logical_cells += count
                    if count < 1 or logical_cells > limits.max_table_cells:
                        raise ResourceLimitError(ParseErrorCode.RESOURCE_LIMIT_EXCEEDED)
            if not any(
                node.get("Type", "").endswith("/officeDocument")
                and node.get("Target", "").lstrip("/") == "word/document.xml"
                and node.get("TargetMode", "").lower() != "external"
                for node in root_relationships.iter()
            ):
                raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT)
    except ResumeParsingError:
        raise
    except (BadZipFile, OSError, RuntimeError, ValueError, KeyError, NotImplementedError):
        raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT) from None
    return tuple(dict.fromkeys(warnings))


def validate_upload(
    content: bytes | BinaryIO,
    filename: str,
    *,
    mime_type: str | None = None,
    limits: ParsingLimits | None = None,
) -> ValidatedUpload:
    limits = limits if limits is not None else ParsingLimits()
    if not isinstance(limits, ParsingLimits):
        raise UploadValidationError(ParseErrorCode.INVALID_LIMITS)
    file_type = validate_filename(filename)
    if mime_type is not None:
        if not isinstance(mime_type, str):
            raise UploadValidationError(ParseErrorCode.FILE_FORMAT_MISMATCH)
        supplied = mime_type.partition(";")[0].strip().lower()
        expected = "application/pdf" if file_type == CVFileType.PDF else DOCX_MIME
        if supplied not in (expected, "application/octet-stream"):
            raise UploadValidationError(ParseErrorCode.FILE_FORMAT_MISMATCH)
    data = read_upload(content, limits)
    if file_type == CVFileType.PDF:
        if not data.startswith(b"%PDF-"):
            raise UploadValidationError(ParseErrorCode.FILE_FORMAT_MISMATCH)
        if not data.rstrip(b"\x00\t\r\n ").endswith(b"%%EOF"):
            raise UploadValidationError(ParseErrorCode.CORRUPTED_DOCUMENT)
        return ValidatedUpload(data, file_type)
    if data.startswith(OLE_SIGNATURE):
        raise UploadValidationError(ParseErrorCode.ENCRYPTED_OR_LEGACY_DOCUMENT)
    if not data.startswith((b"PK\x03\x04", b"PK\x05\x06")):
        raise UploadValidationError(ParseErrorCode.FILE_FORMAT_MISMATCH)
    return ValidatedUpload(data, file_type, validate_docx_package(data, limits))
