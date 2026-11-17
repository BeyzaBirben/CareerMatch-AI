import re
import unicodedata
from typing import TYPE_CHECKING

from careermatch.skills.exceptions import SkillErrorCode, SkillExtractionError

if TYPE_CHECKING:
    from careermatch.skills.taxonomy import SkillDefinition, SkillTaxonomy


def alias_key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split()).casefold()


def alias_pattern(value: str, *, case_sensitive: bool = False) -> re.Pattern[str]:
    literal = r"[^\S\n]+".join(re.escape(part) for part in value.split(" "))
    return re.compile(
        r"(?<![\w.+#])" + literal + r"(?![\w+#])", 0 if case_sensitive else re.IGNORECASE
    )


class SkillNormalizer:
    def __init__(self, taxonomy: "SkillTaxonomy") -> None:
        self._aliases: dict[str, SkillDefinition] = {}
        self._patterns = []
        for skill in taxonomy.skills:
            for alias in skill.all_aliases:
                self._aliases[alias_key(alias)] = skill
                self._patterns.append((alias_pattern(alias), skill))

    def identify(self, value: str) -> "SkillDefinition":
        if not isinstance(value, str) or not value.strip() or len(value) > 120:
            raise SkillExtractionError(SkillErrorCode.UNKNOWN_SKILL)
        normalized = " ".join(unicodedata.normalize("NFC", value).split())
        skill = self._aliases.get(alias_key(normalized))
        if skill is not None:
            return skill
        for pattern, candidate in self._patterns:
            if pattern.fullmatch(normalized):
                return candidate
        raise SkillExtractionError(SkillErrorCode.UNKNOWN_SKILL)

    def normalize(self, value: str) -> str:
        return self.identify(value).name

    def normalize_many(self, values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
        if not isinstance(values, (list, tuple)):
            raise SkillExtractionError(SkillErrorCode.UNKNOWN_SKILL)
        return tuple(dict.fromkeys(self.normalize(value) for value in values))
