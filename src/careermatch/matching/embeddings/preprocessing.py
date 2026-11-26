import re
import unicodedata

from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.matching.preprocessing import CONTACT_PATTERN
from careermatch.schemas import CanonicalJob

PREFIX_PATTERN = re.compile(r"^(?:(?:query|passage):\s*)+", re.IGNORECASE)


def job_passage(job: CanonicalJob, max_characters: int = 100_000) -> str:
    return prepare_semantic_text(
        " ".join((job.title, job.description)), max_characters=max_characters
    )


def prepare_semantic_text(value: str, *, max_characters: int = 100_000) -> str:
    if not isinstance(value, str):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT)
    if len(value) > max_characters:
        raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
    value = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    value = "".join(
        character
        for character in value
        if character in "\n\t" or not unicodedata.category(character).startswith("C")
    )
    value = CONTACT_PATTERN.sub(" ", value)
    value = "\n".join(re.sub(r"[^\S\n]+", " ", line).strip() for line in value.split("\n"))
    value = re.sub(r"\n{3,}", "\n\n", value).strip()
    value = PREFIX_PATTERN.sub("", value).strip()
    if not any(character.isalpha() for character in value):
        raise EmbeddingError(EmbeddingErrorCode.INSUFFICIENT_TEXT)
    return value
