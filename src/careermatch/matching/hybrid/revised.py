import re

from careermatch.matching.hybrid.enhanced import (
    YEARS,
    EnhancedInterpreter,
    EnhancedRanker,
    Experience,
    experience,
)
from careermatch.skills import SkillExtractor

VERSION = "experimental-1.2.0"
QUALIFICATION = re.compile(
    r"^(?:[-*•]\s*)?(?:(?:you (?:have|bring|need)|candidates? (?:must have|need))\s+)?"
    r"(?:proficiency in|hands[- ]on experience (?:with|in)|demonstrated expertise in|"
    r"strong working knowledge of|practical experience using|solid knowledge of|"
    r"experience (?:using|with)|strong experience with)\s+",
    re.I,
)
TURKISH = re.compile(
    r"\b(?:konusunda yetkinlik|ile uygulamalı deneyim|konusunda güçlü bilgi)\b", re.I
)
OPTIONAL = re.compile(
    r"\b(?:preferred|optional|desirable|bonus|nice to have|tercihen|artı)\b", re.I
)
NONSPECIFIC = {
    "of",
    "professional",
    "relevant",
    "overall",
    "general",
    "work",
    "industry",
    "mesleki",
    "genel",
    "iş",
}


class RevisedExtractor(SkillExtractor):
    def matches(self, clean_text):
        return tuple(
            m
            for m in super().matches(clean_text)
            if not (
                m.skill.id == "go"
                and clean_text[m.start : m.end] == "go"
                and re.match(r"\s+(?:to|home|back|away|ahead|through)\b", clean_text[m.end :], re.I)
            )
        )


def scoped_experience(text, extractor):
    value = experience(text, extractor)
    if value.kind != "general":
        return value
    for clause in re.split(r"[.;\n]", text):
        for match in YEARS.finditer(clause):
            tail = clause[match.end() :].strip()
            modifier = re.match(
                r"(?:of\s+)?([\w+#.-]+(?:\s+[\w+#.-]+)*?)\s+"
                r"(?:experience|deneyim[i]?|tecrübe(?:si)?)\b",
                tail,
                re.I,
            )
            if modifier and any(word not in NONSPECIFIC for word in modifier[1].casefold().split()):
                return Experience("specific", value.minimum, value.maximum)
            if re.search(r"\bexperience (?:with|using|in)\s+\S", tail, re.I):
                return Experience("specific", value.minimum, value.maximum)
    return value


class RevisedInterpreter(EnhancedInterpreter):
    experience = staticmethod(scoped_experience)
    headings = dict(EnhancedInterpreter.headings)
    headings["background"] = headings.pop("unclassified")
    headings["preferred"] += (
        "additional skills we value",
        "nice-to-have skills",
        "additional skills that you might also bring",
    )
    headings["uncertain"] += ("who you are", "about you", "what we are looking for in you")
    heading_pattern = re.compile(
        r"^\s*[-*•]?\s*("
        + "|".join(re.escape(h) for group in headings.values() for h in group)
        + r")\s*(?::\s*|$)",
        re.I,
    )

    def group_category(self, segment, group, local_kind, kind):
        if local_kind == "background":
            return "unclassified"
        if local_kind in ("learning", "not_required") or re.search(
            r"\b(?:not|never|değil)\b", segment, re.I
        ):
            return kind
        if (
            re.search(r"\b(?:kursu|kitap yardımı)\s*$", segment, re.I)
            and local_kind == "unclassified"
        ):
            return "unclassified"
        if re.search(
            r"\b(?:we use|we teach|our team|you will learn|öğreneceksiniz)\b", segment, re.I
        ):
            return kind
        explicit = QUALIFICATION.match(segment.strip()) or TURKISH.search(segment)
        literal = any(
            re.search(
                re.escape(m.matched_expression)
                + r"\s+(?:experience is required|bilgisi zorunlu)\b",
                segment,
                re.I,
            )
            for m in group
        )
        named_need = any(
            re.search(
                r"\b(?:you (?:need|must know)|adayın bilmesi gereken)\s+"
                + re.escape(m.matched_expression)
                + r"(?:\s|[.,;]|$)",
                segment,
                re.I,
            )
            for m in group
        )
        if explicit or literal or named_need:
            if local_kind == "preferred" or OPTIONAL.search(segment):
                return "preferred"
            return "required"
        return kind

    def interpret(self, job):
        result = super().interpret(job)
        if (
            job.years_required is not None
            and self.experience(job.description, self.extractor).kind == "specific"
        ):
            return result.model_copy(
                update={"minimum_years": None, "experience_scope": "uncertain"}
            )
        if result.minimum_years == 0:
            return result.model_copy(
                update={"minimum_years": None, "experience_scope": "uncertain"}
            )
        return result


class RevisedRanker(EnhancedRanker):
    version = VERSION
    interpreter_type = RevisedInterpreter
    extractor_type = RevisedExtractor
