import hashlib
from typing import Any

from pydantic import HttpUrl, TypeAdapter, ValidationError

from careermatch.contracts.validation import (
    ApplicationUrl,
    external_identifier,
    provider_identifier,
)

URL_ADAPTER = TypeAdapter(ApplicationUrl)


def stable_url_identifier(url: str | HttpUrl) -> str:
    try:
        normalized = str(URL_ADAPTER.validate_python(url))
    except ValidationError:
        raise ValueError("A safe HTTP(S) application URL is required.") from None
    return "url-sha256:" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def job_identity(source: str, external_id: Any = None, *, url: str | HttpUrl | None = None) -> str:
    provider = provider_identifier(source)
    identifier = external_identifier(external_id)
    if identifier is None:
        if url is None:
            raise ValueError("A provider ID or a safe application URL is required.")
        identifier = stable_url_identifier(url)
    return provider + ":" + identifier
