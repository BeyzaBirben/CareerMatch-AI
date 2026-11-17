import re
import unicodedata


def normalize_text(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Text normalization requires a string.")
    value = unicodedata.normalize("NFC", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = value.replace("\u2028", "\n").replace("\u2029", "\n\n")
    value = value.replace("\f", "\n\n")
    cleaned = "".join(
        character
        for character in value
        if character in "\n\t" or unicodedata.category(character) not in ("Cc", "Cs")
    )
    cleaned = cleaned.replace("\u200b", "").replace("\ufeff", "")
    lines = [re.sub(r"[^\S\n]+", " ", line).strip() for line in cleaned.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
