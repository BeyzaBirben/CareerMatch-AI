import re
import unicodedata
from dataclasses import dataclass

from careermatch.matching.exceptions import MatchingError, MatchingErrorCode

CONTACT_PATTERN = re.compile(
    r"https?://\S+|[\w.+-]+@[\w.-]+|(?:\+?\d[\d ()-]{7,}\d)",
    re.IGNORECASE,
)
TOKEN_PATTERN = re.compile(
    r"react\s+native(?!\w)|\.[^\W_]+(?:\.[^\W_]+)*|"
    r"[^\W_]+(?:[._-][^\W_]+)*(?:\+\+|#)?",
    re.UNICODE,
)


def prepare_text(value: str, *, casing: str = "unicode") -> str:
    if not isinstance(value, str) or casing not in ("unicode", "turkish"):
        raise MatchingError(MatchingErrorCode.INVALID_INPUT)
    value = unicodedata.normalize("NFC", value)
    value = "".join(
        character
        for character in value
        if not unicodedata.category(character).startswith("C") or character.isspace()
    )
    value = CONTACT_PATTERN.sub(" ", value)
    if casing == "turkish":
        value = value.replace("I", "ı").replace("İ", "i")
    value = value.casefold().replace("i\u0307", "i")
    return unicodedata.normalize("NFC", " ".join(value.split()))


@dataclass(frozen=True)
class TechnicalTokenizer:
    casing: str = "unicode"

    def __call__(self, value: str) -> list[str]:
        normalized = prepare_text(value, casing=self.casing)
        result = []
        for match in TOKEN_PATTERN.finditer(normalized):
            token = match.group()
            if len(token) <= 80 and any(character.isalpha() for character in token):
                result.append(token.replace(" ", "_"))
        return result
