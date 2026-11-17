import re
import unicodedata
from datetime import UTC, datetime
from typing import Annotated, Any
from urllib.parse import parse_qsl, unquote

from pydantic import AfterValidator, AwareDatetime, BeforeValidator, Field, HttpUrl
from pydantic_core import PydanticCustomError

SECRET_QUERY_KEYS = frozenset(
    {
        "key",
        "apikey",
        "api_key",
        "access_token",
        "token",
        "auth",
        "authorization",
        "secret",
        "client_secret",
        "password",
        "signature",
        "accesstoken",
        "clientsecret",
        "api_token",
        "auth_token",
        "bearer",
        "credential",
    }
)


def text(value: Any) -> str:
    if not isinstance(value, str):
        raise PydanticCustomError("contract_text", "A text value is required.")
    normalized = unicodedata.normalize("NFC", value)
    if any(
        unicodedata.category(character) == "Cc" and character not in "\n\r\t"
        for character in normalized
    ):
        raise PydanticCustomError("contract_text", "Control characters are not allowed.")
    return " ".join(normalized.split())


def nonblank_text(value: Any) -> str:
    normalized = text(value)
    if not normalized:
        raise PydanticCustomError("contract_nonblank", "A nonblank text value is required.")
    return normalized


def optional_text(value: Any) -> str | None:
    if value is None:
        return None
    return text(value) or None


def document_text(value: Any) -> str:
    if not isinstance(value, str):
        raise PydanticCustomError("contract_text", "A text value is required.")
    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    if any(
        unicodedata.category(character) == "Cc" and character not in "\n\t"
        for character in normalized
    ):
        raise PydanticCustomError("contract_text", "Control characters are not allowed.")
    return normalized.strip()


def unique_texts(value: Any) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise PydanticCustomError("contract_sequence", "A list or tuple is required.")
    seen: set[str] = set()
    result = []
    for item in value:
        normalized = nonblank_text(item)
        key = normalized.casefold()
        if key not in seen:
            result.append(normalized)
            seen.add(key)
    return tuple(result)


def optional_texts(value: Any) -> tuple[str, ...] | None:
    if value is None:
        return None
    return unique_texts(value) or None


def provider_identifier(value: Any) -> str:
    normalized = nonblank_text(value).lower()
    if re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", normalized) is None:
        raise PydanticCustomError("contract_provider", "Use a provider identifier.")
    return normalized


def external_identifier(value: Any) -> str | None:
    if value is None:
        return None
    if type(value) is int and value >= 0:
        return str(value)
    if not isinstance(value, str):
        raise PydanticCustomError("contract_identity", "Use a string or nonnegative integer ID.")
    normalized = unicodedata.normalize("NFC", value).strip()
    if not normalized:
        return None
    if len(normalized) > 512 or any(
        unicodedata.category(char).startswith("C") for char in normalized
    ):
        raise PydanticCustomError("contract_identity", "Invalid provider-specific ID.")
    return normalized


def language_code(value: Any) -> str | None:
    normalized = optional_text(value)
    if normalized is None:
        return None
    parts = normalized.replace("_", "-").split("-")
    normalized = parts[0].lower() + ("-" + parts[1].upper() if len(parts) == 2 else "")
    if len(parts) > 2 or re.fullmatch(r"[a-z]{2,3}(?:-[A-Z]{2})?", normalized) is None:
        raise PydanticCustomError("contract_language", "Use a language code with optional region.")
    return normalized


def iso_datetime(value: Any) -> Any:
    if not isinstance(value, (datetime, str)):
        raise PydanticCustomError("contract_datetime", "Use an aware datetime or ISO datetime.")
    return value


def utc_datetime(value: datetime) -> datetime:
    return value.astimezone(UTC)


def safe_application_url(value: HttpUrl) -> HttpUrl:
    if value.username is not None or value.password is not None:
        raise PydanticCustomError("contract_url_credentials", "URL credentials are not allowed.")
    parameters = parse_qsl(value.query or "", keep_blank_values=True)
    parameters += parse_qsl(value.fragment or "", keep_blank_values=True)
    for key, _ in parameters:
        normalized = unquote(key).casefold().replace("-", "_")
        if normalized in SECRET_QUERY_KEYS:
            raise PydanticCustomError(
                "contract_url_credentials", "Secret URL parameters are forbidden."
            )
    return value


def optional_url(value: Any) -> Any:
    return None if isinstance(value, str) and not value.strip() else value


def machine_code(value: Any) -> str:
    normalized = nonblank_text(value).upper()
    if re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", normalized) is None:
        raise PydanticCustomError("contract_code", "Use an ASCII machine-readable code.")
    return normalized


Text = Annotated[str, BeforeValidator(nonblank_text)]
OptionalText = Annotated[str | None, BeforeValidator(optional_text)]
DocumentText = Annotated[str, BeforeValidator(document_text)]
TextList = Annotated[tuple[str, ...], BeforeValidator(unique_texts)]
OptionalTextList = Annotated[tuple[str, ...] | None, BeforeValidator(optional_texts)]
ProviderIdentifier = Annotated[str, BeforeValidator(provider_identifier)]
ExternalIdentifier = Annotated[str | None, BeforeValidator(external_identifier)]
LanguageCode = Annotated[str | None, BeforeValidator(language_code)]
UtcDatetime = Annotated[AwareDatetime, BeforeValidator(iso_datetime), AfterValidator(utc_datetime)]
ApplicationUrl = Annotated[HttpUrl, AfterValidator(safe_application_url)]
NonNegativeFloat = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
UnitScore = Annotated[float, Field(strict=True, ge=0, le=1, allow_inf_nan=False)]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]
NonNegativeInt = Annotated[int, Field(strict=True, ge=0)]
MachineCode = Annotated[str, BeforeValidator(machine_code)]
