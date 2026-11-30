import re
from collections import defaultdict

from careermatch.matching.hybrid.models import Category, JobRequirements, Requirement
from careermatch.schemas import CanonicalJob
from careermatch.skills import MentionStatus, SkillExtractionError, SkillExtractor, SkillNormalizer

HEADINGS = {
    "required": (
        "requirements",
        "required skills",
        "must have",
        "minimum qualifications",
        "gereksinimler",
        "aranan nitelikler",
        "zorunlu beceriler",
        "gerekli yetkinlikler",
    ),
    "preferred": (
        "preferred qualifications",
        "nice to have",
        "desirable skills",
        "tercih sebebi",
        "tercihen",
        "ek nitelikler",
    ),
}
HEAD = re.compile(
    r"^\s*[-*•]?\s*("
    + "|".join(term for group in HEADINGS.values() for term in group)
    + r")\s*(?::\s*|$)",
    re.I,
)
CLAUSES = re.compile(r"[^;\n]+?(?=[;\n]|\.(?:\s|$)|,\s*(?:but|ancak)\b|$)", re.I)
ALTERNATIVE = re.compile(r"\s*(?:or|veya|ya da)\s*", re.I)
NEGATIVE = re.compile(
    r"\b(?:not (?:required|necessary)|no prior|gerekli değil|zorunlu değil)\b", re.I
)
REQUIRES = re.compile(
    r"\b(?:requires?|must know|required to know|must have|experience with either)\b", re.I
)
GENERAL_YEARS = re.compile(
    r"(?:\b(?:minimum(?: of)?|at least|requires?|en az)\s+)(\d{1,2})\+?\s*"
    r"(?:years?(?: of)?\s+(?:(?:professional|overall|general|work|industry)\s+)?experience"
    r"|yıl(?:lık)?\s+(?:(?:genel|mesleki|iş)\s+)?(?:deneyim|tecrübe))\b",
    re.I,
)
YEARS = re.compile(r"\b\d{1,2}\+?\s*(?:years?|yıl(?:lık)?)\b", re.I)
SPECIFIC = re.compile(r"\b(?:experience\s+(?:in|with|using)|(?:deneyim|tecrübe)\s*[:(])\b", re.I)


def unknown_label(value: str) -> str:
    return (
        value if re.fullmatch(r"[\w.+#-]{1,60}(?: [\w.+#-]{1,30})?", value) else "UNRESOLVED_SKILL"
    )


class RequirementInterpreter:
    def __init__(self, extractor: SkillExtractor) -> None:
        self.extractor = extractor
        self.normalizer = SkillNormalizer(extractor.taxonomy)
        self.ids = {skill.id: skill.name for skill in extractor.taxonomy.skills}

    headings = HEADINGS
    heading_pattern = HEAD

    def clause_category(self, segment: str, category: Category) -> Category:
        return category

    def group_category(self, segment, group, local_kind, kind):
        return kind

    def structured(self, value: str) -> str:
        return self.ids.get(value) or self.normalizer.normalize(value)

    def interpret(self, job: CanonicalJob) -> JobRequirements:
        units = []
        unknown = set()
        warnings = set()
        supplied = set()
        explicit = defaultdict(set)
        for kind, values in (
            ("required", job.required_skills),
            ("preferred", job.preferred_skills),
        ):
            if len(values) > 256 or any(len(value) > 256 for value in values):
                raise ValueError("Structured job requirements exceed the resource limit.")
            if values:
                supplied.add(kind)
            for value in values:
                parts = re.split(r"\s+(?:or|veya|ya da)\s+", value, flags=re.I)
                names = []
                for part in parts:
                    try:
                        names.append(self.structured(part))
                    except SkillExtractionError:
                        unknown.add(unknown_label(part))
                if len(parts) != len(names):
                    warnings.add("UNKNOWN_JOB_SKILL")
                    continue
                names = tuple(dict.fromkeys(names))
                units.append(Requirement(category=kind, skills=names, source="structured"))
                for name in names:
                    explicit[name].add(kind)

        text = job.description
        mentions = self.extractor.extract(text).mentions if text else ()
        cursor = 0
        section: Category = "unclassified"
        for clause in CLAUSES.finditer(text):
            segment = clause.group().lstrip("., ")
            if not segment.strip():
                continue
            heading = self.heading_pattern.match(segment)
            if heading:
                section = next(
                    key for key, group in self.headings.items() if heading[1].casefold() in group
                )
            elif re.match(r"^\s*[\w ]{2,45}:\s*", segment) or re.search(
                r"\b(?:our company|our team|we use|bizim ekip|şirketimiz|ekibimiz|"
                r"benefits|about us)\b",
                segment,
                re.I,
            ):
                section = "unclassified"
            elif section != "unclassified" and not re.match(r"\s*[-*•]", segment):
                if clause.start() and text[clause.start() - 1 : clause.start()] != "\n":
                    section = "unclassified"
            items = []
            while cursor < len(mentions) and mentions[cursor].evidence.start < clause.end():
                mention = mentions[cursor]
                cursor += 1
                if mention.evidence.start >= clause.start():
                    items.append(mention)
            local_kind = section
            marker = REQUIRES.search(clause.group())
            if marker and items and items[0].evidence.start >= clause.start() + marker.end():
                local_kind = "required"
            if re.search(r"\b(?:preferred|tercih edilir)\s*[.!]?$", segment, re.I):
                local_kind = "preferred"
            if re.search(r"\b(?:is|are)\s+required\b", segment, re.I):
                local_kind = "required"
            negative = NEGATIVE.search(segment)
            if negative:
                local_kind = "not_required" if len(items) == 1 else "uncertain"
            local_kind = self.clause_category(segment, local_kind)
            gaps = []
            previous = clause.start()
            for mention in items:
                gaps.append(text[previous : mention.evidence.start])
                previous = mention.evidence.end
            gaps.append(text[previous : clause.end()])
            remainder = self.heading_pattern.sub("", " ".join(gaps).lstrip("., "))
            if heading and local_kind in ("required", "preferred"):
                for token in re.split(
                    r"[,;]|\b(?:or|and|ve|veya|ya da|ile)\b", remainder, flags=re.I
                ):
                    term = token.strip(" -*•.\t")
                    if re.fullmatch(r"[A-Z][\w.+#-]{1,59}", term):
                        unknown.add(term)
                        warnings.add("UNKNOWN_JOB_SKILL")
            explicit_list = (
                local_kind in ("required", "preferred")
                and re.fullmatch(
                    r"[\s,/*•&()\-]*",
                    re.sub(r"\b(?:or|and|ve|veya|ya da|ile)\b", "", remainder, flags=re.I),
                )
                is not None
            )
            pos = 0
            while pos < len(items):
                start = pos
                pos += 1
                while pos < len(items) and ALTERNATIVE.fullmatch(
                    text[items[pos - 1].evidence.end : items[pos].evidence.start]
                ):
                    pos += 1
                group = items[start:pos]
                names = tuple(dict.fromkeys(item.name for item in group))
                kind = local_kind
                if (
                    kind not in ("learning", "not_required")
                    and not negative
                    and any(
                        item.status != MentionStatus.POSITIVE
                        and not (explicit_list and item.rule_id == "ambiguous_alias")
                        for item in group
                    )
                ):
                    kind = "uncertain"
                kind = self.group_category(segment, group, local_kind, kind)
                if re.search(
                    r"(?:\bor|\bveya|\bya da)\s*$",
                    text[clause.start() : group[0].evidence.start],
                    re.I,
                ) or re.match(
                    r"\s+(?:or|veya|ya da)\b", text[group[-1].evidence.end : clause.end()], re.I
                ):
                    kind = "uncertain"
                if kind != "unclassified" and any(explicit[n] - {kind} for n in names):
                    warnings.add("CONTRADICTORY_REQUIREMENTS")
                if kind in supplied or any(explicit[n] for n in names):
                    continue
                units.append(
                    Requirement(
                        category=kind,
                        skills=names,
                        source="description",
                        locations=tuple((item.evidence.start, item.evidence.end) for item in group),
                    )
                )
        classifications = defaultdict(set)
        for unit in units:
            if unit.category in ("required", "preferred", "not_required"):
                for name in unit.skills:
                    classifications[name].add(unit.category)
        unique = {}
        for unit in units:
            kind = unit.category
            if any(len(classifications[name]) > 1 for name in unit.skills):
                warnings.add("CONTRADICTORY_REQUIREMENTS")
                kind = "uncertain"
            key = kind, tuple(sorted(unit.skills))
            if key not in unique:
                unique[key] = Requirement(
                    category=kind, skills=unit.skills, source=unit.source, locations=unit.locations
                )
        years = job.years_required
        scope = "general"
        general = []
        for clause in CLAUSES.finditer(text):
            phrase = clause.group()
            if not YEARS.search(phrase):
                continue
            known = GENERAL_YEARS.search(phrase)
            with_skill = any(
                clause.start() <= item.evidence.start < clause.end() for item in mentions
            )
            if with_skill or SPECIFIC.search(phrase):
                scope = "specific"
            elif known:
                general.append(float(known[1]))
            else:
                scope = "uncertain" if scope != "specific" else scope
        if len(set(general + ([] if years is None else [years]))) > 1:
            scope = "uncertain"
            warnings.add("CONTRADICTORY_EXPERIENCE")
        if years is None and scope == "general" and general:
            years = general[0]
        return JobRequirements(
            units=tuple(unique.values()),
            unknown=sorted(unknown),
            minimum_years=years,
            experience_scope=scope,
            warnings=sorted(warnings),
        )
