import bisect
import re
from dataclasses import dataclass

from careermatch.skills.exceptions import SkillErrorCode, SkillExtractionError
from careermatch.skills.normalization import alias_key, alias_pattern
from careermatch.skills.taxonomy import SkillDefinition, SkillTaxonomy

NON_SKILL_TEXT = re.compile(r"(?:https?://|www\.)\S+|[\w.+-]+@[\w.-]+\.\w+", re.IGNORECASE)


@dataclass(frozen=True)
class AliasMatch:
    skill: SkillDefinition
    alias: str
    start: int
    end: int


class SkillMatcher:
    def __init__(self, taxonomy: SkillTaxonomy) -> None:
        self._patterns = [
            (
                skill,
                alias,
                alias_pattern(
                    alias,
                    case_sensitive=alias_key(alias)
                    in {alias_key(value) for value in skill.case_sensitive_aliases},
                ),
            )
            for skill in taxonomy.skills
            for alias in skill.all_aliases
        ]

    def find(self, text: str, max_mentions: int) -> tuple[AliasMatch, ...]:
        excluded = [match.span() for match in NON_SKILL_TEXT.finditer(text)]
        excluded_starts = [start for start, _ in excluded]
        found = []
        for skill, alias, pattern in self._patterns:
            for match in pattern.finditer(text):
                index = bisect.bisect_right(excluded_starts, match.start()) - 1
                intersects_current = index >= 0 and excluded[index][1] > match.start()
                intersects_next = index + 1 < len(excluded) and excluded[index + 1][0] < match.end()
                if intersects_current or intersects_next:
                    continue
                found.append(AliasMatch(skill, alias, *match.span()))
                if len(found) > max_mentions:
                    raise SkillExtractionError(SkillErrorCode.RESOURCE_LIMIT_EXCEEDED)
        selected: list[AliasMatch] = []
        for match in sorted(
            found, key=lambda value: (-(value.end - value.start), value.start, value.skill.id)
        ):
            overlapping = [
                other for other in selected if match.start < other.end and other.start < match.end
            ]
            if not overlapping:
                selected.append(match)
            elif all(
                other.skill.id == match.skill.id or match.skill.id in other.skill.suppresses
                for other in overlapping
            ):
                continue
            else:
                raise SkillExtractionError(SkillErrorCode.INVALID_TAXONOMY)
        return tuple(sorted(selected, key=lambda match: (match.start, match.end, match.skill.id)))
