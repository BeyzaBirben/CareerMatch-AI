import re
from bisect import bisect_left
from collections.abc import Iterator, Mapping

from careermatch.matching.hybrid.models import ExperienceEvidence, ExperienceKind, ExperienceScope
from careermatch.schemas import CanonicalJob
from careermatch.skills import SkillMention

NUMBERS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "sıfır": 0,
    "bir": 1,
    "iki": 2,
    "üç": 3,
    "dört": 4,
    "beş": 5,
    "altı": 6,
    "yedi": 7,
    "sekiz": 8,
    "dokuz": 9,
    "on": 10,
    "on bir": 11,
    "on iki": 12,
}
NUMBER = r"(?:\d{1,2}(?:[.,]\d{1,2})?|" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + ")"
DURATION = re.compile(
    rf"(?<![\w./-])(?:(?:between\s+(?P<between_low>{NUMBER})\s+and\s+"
    rf"(?P<between_high>{NUMBER}))|(?P<low>{NUMBER})(?:[ \t]*(?:[-–—]|[ \t]to[ \t]|"
    rf"[ \t]ile[ \t])[ \t]*(?P<high>{NUMBER}))?)"
    r"\+?[ \t]*(?P<unit>years?|months?|yıl(?:lık)?|sene|ay(?:lık)?)\b",
    re.IGNORECASE,
)
SENTENCE_BREAK = re.compile(r"[;\n]+|(?<=[.!?])\s+")
EXPERIENCE_TERM = (
    r"(?:experience|deneyim(?:i|in|ine|ini|inde|e|de|li|iyle)?|"
    r"tecrübe(?:si|sine|sini|sinde|ye|de|li|siyle)?)"
)
FOLDED_EXPERIENCE_TERM = (
    r"(?:experience|deneyim(?:i|in|ine|ini|inde|e|de|li|iyle)?|"
    r"tecrube(?:si|sine|sini|sinde|ye|de|li|siyle)?)"
)
EXPERIENCE = re.compile(rf"\b{EXPERIENCE_TERM}\b", re.IGNORECASE)
DEVELOPMENT = re.compile(
    r"\b(?:(?:software|backend|back-end|frontend|front-end|full-stack|web|mobile|"
    r"application|product)\s+development|software engineering|"
    r"(?:yazılım|mobil uygulama|web uygulama)\s+geliştirm(?:e|ede|esinde|eye))\b",
    re.IGNORECASE,
)
PREFERRED = re.compile(
    r"\b(?:preferred|preferably|ideally|desirable|nice to have|a plus|tercihen|"
    r"tercih (?:edilir|sebebidir)|artı (?:avantaj|özellik))\b",
    re.IGNORECASE,
)
NOT_REQUIRED = re.compile(
    rf"\b(?:no\s+(?:(?:prior|previous|professional)\s+)*{EXPERIENCE_TERM}(?:\s+(?:is\s+)?required)?\b"
    rf"|{EXPERIENCE_TERM}\s+(?:(?:is\s+)?not (?:required|necessary)"
    r"|şartı aranmaz|gerekmiyor|gerekmemektedir|gerekli değil|zorunlu değil))\b",
    re.IGNORECASE,
)
LOCAL_NEGATIVE = re.compile(
    r"\b(?:not (?:required|necessary)|şartı aranmaz|zorunlu değil(?:dir)?)\b",
    re.IGNORECASE,
)
CONTRAST_SPLIT = re.compile(
    r"(?:,\s*|\s+)(?:but|however|whereas|yet|ancak|fakat|ama|buna karşın)\s+"
    r"(?!(?:not (?:required|necessary)|zorunlu değil|gerekli değil)\b)",
    re.IGNORECASE,
)
FOLDED_NUMBER = (
    r"(?:\d{1,2}(?:[.,]\d{1,2})?|"
    + "|".join(
        sorted(
            {word.replace("\u0130", "i").casefold().replace("\u0131", "i") for word in NUMBERS},
            key=len,
            reverse=True,
        )
    )
    + ")"
)
NON_QUAL_BENEFITS = re.compile(
    r"\b(?:training (?:is )?provided|paid training|annual leave|eğitim programı|"
    r"yıllık izin|aylık sözleşme|of paid leave)\b",
    re.IGNORECASE,
)
TR_CANDIDATE_FRAME = re.compile(
    r"\b(?:aday(?:lar)?(?:in|dan|da|a)?|başvuran(?:lar)?(?:in|dan)?|"
    r"ariyoruz|beklenmektedir|gerekir|gerekmektedir|şarti aranmaz)\b"
)
NON_CANDIDATE_EN = re.compile(
    rf"\b(?:hire|hiring|recruiting)\s+(?:at|across)\s+all\s+(?:experience\s+)?levels\b|"
    rf"\bfrom\s+(?:new|recent)\s+graduates?\s+to\b|"
    rf"\b(?:our|the|this)\s+(?:[\w-]+\s+){{0,2}}(?:team|teams|company|organization|firm|"
    rf"startup|founders?|co-?founders?|leadership|leaders?|executives?|employees?|staff|"
    rf"engineers?|developers?|colleagues?|peers?|mentors?|clients?|customers?|partners?)"
    rf"\s+(?:has|have|had|includes?|comprises?|consists?|brings?|boasts?|averages?|"
    rf"holds?|spans?|ranges?|serves?|are|is(?!\s+(?:looking|seeking|hiring|recruiting)\b))\b|"
    rf"\b(?:work(?:ing)?\s+(?:alongside|with)|collaborat(?:e|ing)\s+with|learn(?:ing)?\s+from|"
    rf"mentor(?:ed|ing)\s+by|led\s+by|founded\s+by|backed\s+by)\s+(?:[\w-]+\s+){{0,4}}"
    rf"(?:team|engineers?|developers?|leaders?|veterans?|specialists?|experts?|"
    rf"professionals?|founders?)\b|"
    rf"\bjoin(?:ing)?\s+(?:a|an|our)\s+(?:[\w-]+\s+){{0,2}}team\s+(?:that|which|with)\b|"
    rf"\bcombined\s+{FOLDED_NUMBER}\+?\s*(?:years?|yil|sene)\b|"
    rf"\bwe\s+(?:have|bring)\s+(?:been\s+\w+ing\b|(?:over\s+|more\s+than\s+)?{FOLDED_NUMBER}"
    rf"\+?\s*(?:years?|months?)\b)|"
    rf"\bwith\s+(?:over\s+|more\s+than\s+)?{FOLDED_NUMBER}\+?\s*(?:years?|months?)\s+"
    rf"(?:of\s+)?{FOLDED_EXPERIENCE_TERM}\s+in\s+(?:the\s+)?(?:market|industry)\b|"
    rf"^\s*(?:[-*•]\s*)?we\s+are\s+(?!(?:looking\s+for|seeking|hiring|searching\s+for|"
    rf"recruiting)\b)",
    re.IGNORECASE,
)
NON_CANDIDATE_TR = re.compile(
    r"\b(?:ekibimizde|takimimizda|şirketimizde|firmamizda|kurumumuzda|"
    r"kurucularimiz(?:in|da)?|kurucumuz(?:un|da)?|çalişanlarimiz(?:in|da)?|"
    r"müşterilerimiz(?:in|de)?|ortaklarimiz(?:in|da)?)\b|"
    r"\b(?:ekibimiz|takimimiz|şirketimiz|firmamiz|kurumumuz)\b"
    r"(?:[\w\s,çğıöşüÇĞIİÖŞÜ]{0,60}?)\b(?:bulunmaktadir|vardir|içermektedir|oluşmaktadir|"
    r"sahiptir|geliştirmektedir|çalişmaktadir|hizmet\s+vermektedir|yildir|senedir|aydir)\b",
)


def _subclauses(passage: str, offset: int) -> Iterator[tuple[int, int]]:
    cursor = 0
    for split in CONTRAST_SPLIT.finditer(passage):
        if cursor < split.start():
            yield offset + cursor, offset + split.start()
        cursor = split.end()
    if cursor < len(passage):
        yield offset + cursor, offset + len(passage)


def _is_non_candidate_clause(clause: str) -> bool:
    if NON_QUAL_BENEFITS.search(clause):
        return True
    folded = _fold(clause)
    if NON_CANDIDATE_EN.search(folded):
        return True
    return bool(not TR_CANDIDATE_FRAME.search(folded) and NON_CANDIDATE_TR.search(folded))
EXPERIENCE_ALTERNATIVE = re.compile(
    r"\b(?:or (?:an? )?equivalent|or (?:an? )?(?:certification|degree|qualification)|"
    r"veya eşdeğer|ya da eşdeğer|veya sertifika|ya da sertifika)\b",
    re.IGNORECASE,
)
UPPER_BOUND = re.compile(r"\b(?:up to|at most|maximum(?: of)?|en fazla)\s*$", re.IGNORECASE)
STATEMENT_LINK = re.compile(
    r",\s+(?!\d)|\b(?:including|as well as|in addition to|bunun yanı sıra|bunların içinde)\b",
    re.IGNORECASE,
)
FORTUITOUS_AND = re.compile(r"\s+\b(?:and|ve|or|veya|ya da)\b\s+", re.IGNORECASE)
TENURE_VERB = re.compile(
    r"^\s+(?:(?:of )?(?:working|work|developing|building)\s+(?:with|in|using)"
    r"|(?:(?:profesyonel\s+)?çalışma)|(?:kullanarak|çalışmış))\b",
    re.IGNORECASE,
)
QUALIFIER_BREAK = re.compile(
    r",\s+(?!(?:preferred|preferably|ideally|tercihen)\b)|"
    r"\b(?:and|ve)\s+(?=[\w .+#-]{1,50}\b(?:is|are|bilgisi)\s+"
    r"(?:preferred|required|zorunlu|tercih)\b)",
    re.IGNORECASE,
)
NAMED_TARGET = re.compile(
    rf"\b{EXPERIENCE_TERM}\s+(?:with|using)\s+(?:either\s+)?$",
    re.IGNORECASE,
)
BEFORE_SKILL = re.compile(
    r"\s*[:\-]?\s*(?:(?:with|in|using|konusunda|ile|kullanarak|about)\s+)?"
    r"(?:(?:of|prior|professional|practical|relevant|mesleki|genel)\s+)*"
    rf"(?:{EXPERIENCE_TERM}\s+)?"
    r"(?:(?:with|in|using|by using|working with|yazılımında|konusunda)\s+)?"
    r"(?:either\s+)?",
    re.IGNORECASE,
)
AFTER_SKILL = re.compile(
    r"\s*(?:['’]?(?:de|da|te|ta)\s+)?(?:(?:ile|konusunda|kullanarak|in|experience"
    r"|tecrübe|deneyim|deneyimi|of|using|for|with)\s*)*"
    r"[:-]?\s*(?:(?:at least|at most|minimum(?: of)?|at a minimum|en az|en fazla|"
    r"en azından|tercihen|ideally|preferred|preferably)\s+)?",
    re.IGNORECASE,
)
SKILL_LINK = re.compile(r"(?:[,/\s]|\b(?:or|and|ve|veya|ya da)\b)+", re.IGNORECASE)
UNKNOWN_TARGET = re.compile(
    rf"\b{EXPERIENCE_TERM}\s+(?:with|using)\s+\w|"
    rf"^\s+of\s+(?!(?:professional|relevant|industry|general|overall|work|"
    rf"practical|hands-on|{EXPERIENCE_TERM})\b)[\w+#.-]+"
    rf"(?:\s+[\w+#.-]+){{0,3}}\s+{EXPERIENCE_TERM}\b",
    re.IGNORECASE,
)


def _fold(text: str) -> str:
    return text.replace("\u0130", "i").casefold().replace("\u0131", "i")


FOLDED_NUMBERS = {_fold(word): number for word, number in NUMBERS.items()}


def _number(value: str) -> float:
    name = _fold(value)
    return float(FOLDED_NUMBERS[name]) if name in FOLDED_NUMBERS else float(value.replace(",", "."))


def _clauses(text: str) -> Iterator[tuple[int, int]]:
    start = 0
    for boundary in SENTENCE_BREAK.finditer(text):
        yield start, boundary.start()
        start = boundary.end()
    if start < len(text):
        yield start, len(text)


def _sections(
    text: str,
    headings: Mapping[str, str],
) -> Iterator[tuple[int, int, str]]:
    current = "unclassified"
    for start, end in _clauses(text):
        segment = text[start:end]
        lead = segment.lstrip(" \t-*•.")
        heading, colon, rest = lead.partition(":")
        key = " ".join(_fold(heading).split()).rstrip(".")
        if key in headings:
            current = headings[key]
            if colon and rest.strip():
                yield start + len(segment) - len(rest), end, current
        elif colon and re.fullmatch(r"[\w' -]{2,45}", heading):
            current = "unclassified"
            yield start, end, current
        else:
            yield start, end, current


def _window_bounds(text: str, durations: list[re.Match[str]]) -> list[tuple[int, int]]:
    boundaries = [0]
    for left, right in zip(durations, durations[1:], strict=False):
        between = text[left.end() : right.start()]
        link = STATEMENT_LINK.search(between)
        if not link:
            link = FORTUITOUS_AND.search(between)
        boundaries.append(left.end() + link.end() if link else right.start())
    boundaries.append(len(text))
    return list(zip(boundaries, boundaries[1:], strict=False))


def _targets(
    text: str, marks: list[SkillMention], left: int, right: int, start: int, end: int
) -> tuple[str, ...]:
    before = [mark for mark in marks if mark.evidence.end <= start]
    after = [mark for mark in marks if mark.evidence.start >= end]
    target = []
    if (
        before
        and start - before[-1].evidence.end <= 120
        and AFTER_SKILL.fullmatch(text[before[-1].evidence.end : start])
    ):
        target = [before[-1]]
        for mark in reversed(before[:-1]):
            if not SKILL_LINK.fullmatch(text[mark.evidence.end : target[-1].evidence.start]):
                break
            target.append(mark)
        target.reverse()
    if after and after[0].evidence.start - end <= 120:
        first = after[0]
        bridge = text[end : first.evidence.start]
        has_link = bool(
            (bridge.strip() and BEFORE_SKILL.fullmatch(bridge)) or NAMED_TARGET.search(bridge)
        )
        named_experience = EXPERIENCE.match(text[first.evidence.end : right].lstrip())
        if has_link or named_experience:
            target.append(first)
            for mark in after[1:]:
                if not SKILL_LINK.fullmatch(text[target[-1].evidence.end : mark.evidence.start]):
                    break
                target.append(mark)
    return tuple(dict.fromkeys(mark.name for mark in target if mark.evidence.start >= left))


def _kind(fragment: str, section: str, uncertain: bool) -> ExperienceKind:
    qualifier_scope = QUALIFIER_BREAK.split(fragment, maxsplit=1)[0]
    if uncertain or EXPERIENCE_ALTERNATIVE.search(qualifier_scope):
        return "uncertain"
    if PREFERRED.search(qualifier_scope):
        return "preferred"
    if LOCAL_NEGATIVE.search(qualifier_scope):
        return "not_required"
    return "preferred" if section == "preferred" else "mandatory"


def _experience_samples(
    text: str,
    mentions: tuple[SkillMention, ...],
    headings: Mapping[str, str],
) -> Iterator[ExperienceEvidence]:
    mention_starts = [mention.evidence.start for mention in mentions]
    for sec_start, sec_end, section in _sections(text, headings):
        if section in ("background", "learning", "non_requirement"):
            continue
        for start, end in _subclauses(text[sec_start:sec_end], sec_start):
            passage = text[start:end]
            if _is_non_candidate_clause(passage):
                continue
            durations = list(DURATION.finditer(passage))
            absent = NOT_REQUIRED.search(passage)
            if absent and (not durations or absent.end() < durations[0].start()):
                first, last = start + absent.start(), start + absent.end()
                marks = list(
                    mentions[bisect_left(mention_starts, start) : bisect_left(mention_starts, end)]
                )
                skills = _targets(text, marks, start, end, first, last)
                qualified = bool(
                    skills or re.match(r"\s+(?:with|using)\s+\w", text[last:end], re.I)
                )
                yield ExperienceEvidence(
                    scope="specific" if qualified else "general",
                    kind="not_required",
                    minimum_years=0.0,
                    skills=skills,
                    source="description",
                    location=(first, last),
                )
            if not durations:
                continue
            for duration, (low, high) in zip(
                durations, _window_bounds(passage, durations), strict=True
            ):
                left, right = start + low, start + high
                fragment = text[left:right]
                first, last = start + duration.start(), start + duration.end()
                window_start = bisect_left(mention_starts, left)
                window_end = bisect_left(mention_starts, right, lo=window_start)
                marks = [
                    mark
                    for mark in mentions[window_start:window_end]
                    if mark.evidence.end <= right
                ]
                skills = _targets(text, marks, left, right, first, last)
                work_duration = TENURE_VERB.match(text[last:right])
                includes_tenure = bool(skills and re.match(r"^\s*including\b", fragment, re.I))
                general_field = DEVELOPMENT.search(fragment)
                if not (
                    EXPERIENCE.search(fragment)
                    or general_field
                    or work_duration
                    or includes_tenure
                ):
                    continue
                scope: ExperienceScope = "general"
                if skills or (not general_field and UNKNOWN_TARGET.search(text[last:right])):
                    scope = "specific"
                elif work_duration and not general_field:
                    scope = "uncertain"
                months = duration["unit"].casefold().startswith(("month", "ay"))
                divisor = 12 if months else 1
                minimum = _number(duration["between_low"] or duration["low"]) / divisor
                high_value = duration["between_high"] or duration["high"]
                maximum = _number(high_value) / divisor if high_value else None
                inverted = maximum is not None and maximum < minimum
                upper_only = UPPER_BOUND.search(text[left:first]) is not None
                kind = _kind(fragment, section, inverted or upper_only or scope == "uncertain")
                if upper_only:
                    minimum, maximum = None, minimum
                yield ExperienceEvidence(
                    scope=scope,
                    kind=kind,
                    minimum_years=None if inverted else minimum,
                    maximum_years=None if inverted else maximum,
                    unit="months" if months else "years",
                    skills=skills,
                    source="description",
                    location=(first, last),
                )


def interpret_experience(
    job: CanonicalJob,
    mentions: tuple[SkillMention, ...],
    *,
    headings: Mapping[str, tuple[str, ...]] | None = None,
) -> tuple[tuple[ExperienceEvidence, ...], float | None, ExperienceScope, tuple[str, ...]]:
    declared = job.years_required
    sections = {
        _fold(heading): section for section, names in (headings or {}).items() for heading in names
    }
    evidence = tuple(_experience_samples(job.description, mentions, sections))
    general = {
        sample.minimum_years
        for sample in evidence
        if sample.scope == "general"
        and (
            sample.kind == "mandatory"
            or (sample.kind == "not_required" and sample.minimum_years == 0)
        )
        and sample.minimum_years is not None
    }
    specific = any(sample.scope == "specific" for sample in evidence)
    if declared is not None:
        evidence = (
            ExperienceEvidence(
                scope="general",
                kind="mandatory",
                minimum_years=declared,
                unit="years",
                source="structured",
            ),
            *evidence,
        )
    combined = general if declared is None else general | {declared}
    if len(combined) > 1:
        return evidence, declared, "uncertain", ("CONTRADICTORY_EXPERIENCE",)
    if specific and not general:
        return evidence, declared, "specific", ()
    if combined:
        return evidence, next(iter(combined)), "general", ()
    return evidence, None, "uncertain", ()
