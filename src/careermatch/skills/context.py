import bisect
import re
from dataclasses import dataclass

from careermatch.skills.matching import AliasMatch
from careermatch.skills.models import MentionStatus
from careermatch.skills.normalization import alias_key
from careermatch.skills.taxonomy import SkillTaxonomy

CLAUSE_BREAK = re.compile(
    r"(?<=[.!?;])\s+|\n+|\b(?:but|however|whereas|although|ama|fakat|ancak|and now|ve şimdi)\b",
    re.IGNORECASE,
)
NEGATIVE_PREFIX = re.compile(
    r"\b(?:no|without|lack|lacking|never|not|don't|doesn't|do not|does not)\b",
    re.IGNORECASE,
)
NEGATIVE_SUFFIX = re.compile(
    r"\b(?:deneyimim|deneyimi|bilgim|bilgisi)\s+(?:yok|bulunmuyor)\b|"
    r"\b(?:bilmiyorum|bilmiyor|kullanmadım|kullanmadim|çalışmadım|calismadim|"
    r"gerekmiyor|desteklenmiyor|gerekli değil|eksik)\b|"
    r"\bnot\s+(?:required|supported|used|known|available)\b|"
    r"\b(?:missing|unsupported)\b|^\W*none\b",
    re.IGNORECASE,
)
LEARNING = re.compile(
    r"\b(?:learning|studying|interested|aspire|aspiring|want to learn|plan to learn|"
    r"öğreniyorum|öğrenmek|öğrenmeyi|ilgileniyorum|hedefliyorum)\b",
    re.IGNORECASE,
)
UNCERTAIN = re.compile(
    r"\b(?:maybe|might|possibly|perhaps|uncertain|not sure|belki|olabilir|emin değilim)\b",
    re.IGNORECASE,
)
USAGE = re.compile(
    r"\b(?:using|used|developed|built|implemented|programmed|coded|worked with|experience with|"
    r"proficient in|kullanarak|kullandım|kullanıyorum|geliştirdim|çalıştım)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ContextDecision:
    status: MentionStatus
    rule: str


class TextContext:
    def __init__(self, text: str, taxonomy: SkillTaxonomy, matches: tuple[AliasMatch, ...]) -> None:
        self._text = text
        self._ranges = []
        start = 0
        for separator in CLAUSE_BREAK.finditer(text):
            self._ranges.append((start, separator.start()))
            start = separator.end()
        self._ranges.append((start, len(text)))
        self._starts = [start for start, _ in self._ranges]
        self._list_lines: set[int] = set()
        headings = {alias_key(value) for value in taxonomy.skill_headings}
        boundaries = headings | {alias_key(value) for value in taxonomy.section_headings}
        in_skills = False
        offset = 0
        match_starts = [match.start for match in matches]
        for line in text.splitlines(keepends=True):
            stripped = line.strip()
            header, separator, remainder = stripped.partition(":")
            key = alias_key(header.rstrip(":"))
            if key in boundaries:
                in_skills = key in headings
            if in_skills:
                characters = list(line)
                if separator and key in headings:
                    heading_end = line.index(":") + 1
                    characters[:heading_end] = " " * heading_end
                begin = bisect.bisect_left(match_starts, offset)
                finish = bisect.bisect_left(match_starts, offset + len(line))
                for match in matches[begin:finish]:
                    if offset <= match.start and match.end <= offset + len(line):
                        characters[match.start - offset : match.end - offset] = " " * (
                            match.end - match.start
                        )
                leftover = re.sub(
                    r"\b(?:and|ve|ile)\b", "", "".join(characters), flags=re.IGNORECASE
                )
                if re.fullmatch(r"[\s,;|/&()+:•*\-]*", leftover):
                    self._list_lines.add(offset)
            offset += len(line)

    def decide(self, match: AliasMatch, *, require_usage: bool) -> ContextDecision:
        index = max(0, bisect.bisect_right(self._starts, match.start) - 1)
        start, end = self._ranges[index]
        prefix = self._text[max(start, match.start - 100) : match.start]
        suffix = self._text[match.end : min(end, match.end + 100)]
        negative_prefix = re.sub(r"\bnot\s+(?:only|sure)\b", "", prefix, flags=re.IGNORECASE)
        if NEGATIVE_PREFIX.search(negative_prefix) or NEGATIVE_SUFFIX.search(suffix):
            return ContextDecision(MentionStatus.NEGATED, "negated_context")
        if LEARNING.search(prefix) or LEARNING.search(suffix):
            return ContextDecision(MentionStatus.LEARNING, "learning_context")
        if UNCERTAIN.search(prefix) or UNCERTAIN.search(suffix) or suffix.lstrip().startswith("?"):
            return ContextDecision(MentionStatus.AMBIGUOUS, "uncertain_context")
        line_start = self._text.rfind("\n", 0, match.start) + 1
        list_context = line_start in self._list_lines
        surrounding = prefix + " " + suffix
        disallowed = any(
            re.search(r"\b" + re.escape(term) + r"\b", surrounding, re.IGNORECASE)
            for term in match.skill.nontechnical_terms
        )
        disallowed |= any(
            re.match(r"\s*" + re.escape(term) + r"\b", suffix, re.IGNORECASE)
            for term in match.skill.nontechnical_followers
        )
        restricted = alias_key(match.alias) in {
            alias_key(value) for value in match.skill.restricted_aliases
        }
        if restricted and disallowed:
            return ContextDecision(MentionStatus.AMBIGUOUS, "ambiguous_alias")
        technical_term = any(
            re.search(r"\b" + re.escape(term) + r"\b", surrounding, re.IGNORECASE)
            for term in match.skill.context_terms
        )
        usage = bool(USAGE.search(prefix))
        if list_context:
            return ContextDecision(MentionStatus.POSITIVE, "skill_list")
        if usage or technical_term:
            return ContextDecision(MentionStatus.POSITIVE, "technical_usage")
        if restricted:
            return ContextDecision(MentionStatus.AMBIGUOUS, "ambiguous_alias")
        if require_usage:
            return ContextDecision(MentionStatus.AMBIGUOUS, "usage_required")
        return ContextDecision(MentionStatus.POSITIVE, "explicit_mention")
