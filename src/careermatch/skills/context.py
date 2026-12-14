import bisect
import re
from collections.abc import Iterator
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
    r"gerekmiyor|desteklenmiyor|gerekli değil)\b|"
    r"\bnot\s+(?:required|supported|used|known|available)\b|"
    r"\bunsupported\b|^\W*none\b|"
    r"\b(?:bilgim|bilgisi|deneyimim|deneyimi|tecrübem|yetkinliğim)\s+eksik\b|"
    r"^\s*(?:(?:experience|knowledge|skills?)\s+)?(?:(?:is|are)\s+)?missing"
    r"(?=\s*(?:$|[.,!?;)]|from my skill ?set\b))|"
    r"^\s*eksik(?=\s*(?:$|[.,!?;)]))",
    re.IGNORECASE,
)
COORDINATION = re.compile(r"(?:[^\S\n]|[,/&+]|\b(?:and|or|ve|veya|ile|ya da)\b)*", re.I)
LEARNING_PREFIX = re.compile(
    r"\blearning\s*[:\-]?\s*$|"
    r"\b(?:currently|now|am|started|began|continue|keep|actively|still|been|I'm)\s+learning\b|"
    r"\blearning\s+(?:about|to use|how to use)\b|"
    r"\b(?:studying|interested|aspire|aspiring|want to learn|plan to learn|"
    r"öğrenmek istediğim|öğrenmeyi planladığım)\b",
    re.IGNORECASE,
)
LEARNING_SUFFIX = re.compile(
    r"\b(?:öğreniyorum|öğrenmek|öğrenmeyi|ilgileniyorum|hedefliyorum)\b|"
    r"^\s*[(\-:]\s*(?:currently\s+)?(?:learning|studying)\b",
    re.IGNORECASE,
)
UNCERTAIN = re.compile(
    r"\b(?:maybe|might|possibly|perhaps|uncertain|not sure|belki|olabilir|emin değilim)\b",
    re.IGNORECASE,
)
INSTRUMENTAL_USAGE = re.compile(
    r"^\s+(?:ile|kullanarak)\s+.*\b(?:çalıştım|geliştirdim|inceledim|taradım|temizledim|"
    r"işledim|oluşturdum|analiz ettim|doldurdum)\b",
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


def _predicate_contexts(
    text: str, matches: tuple[AliasMatch, ...]
) -> Iterator[tuple[int, tuple[int, int, int, int]]]:
    first = 0
    while first < len(matches):
        stop = first + 1
        while stop < len(matches) and COORDINATION.fullmatch(
            text, matches[stop - 1].end, matches[stop].start
        ):
            stop += 1
        start = matches[first].start
        end = matches[stop - 1].end
        left = matches[first - 1].end if first else 0
        right = matches[stop].start if stop < len(matches) else len(text)
        bounds = (max(left, start - 100), start, end, min(right, end + 100))
        for match in matches[first:stop]:
            yield match.start, bounds
        first = stop


class TextContext:
    def __init__(self, text: str, taxonomy: SkillTaxonomy, matches: tuple[AliasMatch, ...]) -> None:
        self._text = text
        self._predicates = dict(_predicate_contexts(text, matches))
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
        left, first, last, right = self._predicates[match.start]
        before = self._text[max(start, left) : first]
        after = self._text[last : min(end, right)]
        negative_prefix = re.sub(r"\bnot\s+(?:only|sure)\b", "", before, flags=re.IGNORECASE)
        if NEGATIVE_PREFIX.search(negative_prefix) or NEGATIVE_SUFFIX.search(after):
            return ContextDecision(MentionStatus.NEGATED, "negated_context")
        if LEARNING_PREFIX.search(before) or LEARNING_SUFFIX.search(after):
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
        usage = bool(USAGE.search(prefix) or INSTRUMENTAL_USAGE.search(after))
        if list_context:
            return ContextDecision(MentionStatus.POSITIVE, "skill_list")
        if usage or technical_term:
            return ContextDecision(MentionStatus.POSITIVE, "technical_usage")
        if restricted:
            return ContextDecision(MentionStatus.AMBIGUOUS, "ambiguous_alias")
        if require_usage:
            return ContextDecision(MentionStatus.AMBIGUOUS, "usage_required")
        return ContextDecision(MentionStatus.POSITIVE, "explicit_mention")
