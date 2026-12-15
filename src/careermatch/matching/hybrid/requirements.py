import re
from collections import defaultdict

from careermatch.matching.hybrid.experience_evidence import interpret_experience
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


class ResearchRequirementInterpreter:
    def __init__(self, extractor: SkillExtractor) -> None:
        self.extractor = extractor
        self.normalizer = SkillNormalizer(extractor.taxonomy)
        self.skill_definitions = {skill.id: skill for skill in extractor.taxonomy.skills}
        self.ids = {key: skill.name for key, skill in self.skill_definitions.items()}

    headings = HEADINGS
    heading_pattern = HEAD

    def clause_category(self, segment: str, category: Category) -> Category:
        return category

    def group_category(self, segment, group, local_kind, kind):
        return kind

    def structured(self, value: str) -> str:
        return self.ids.get(value) or self.normalizer.normalize(value)

    def structured_evidence(self, job: CanonicalJob):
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

        return units, unknown, warnings, supplied, explicit

    def interpret(self, job: CanonicalJob) -> JobRequirements:
        units, unknown, warnings, supplied, explicit = self.structured_evidence(job)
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
            units=self.unique_units(units, warnings),
            unknown=sorted(unknown),
            minimum_years=years,
            experience_scope=scope,
            warnings=sorted(warnings),
        )

    @staticmethod
    def unique_units(units, warnings):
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
        return tuple(unique.values())


LIVE_HEADINGS = {
    "required": (
        *HEADINGS["required"],
        "required qualifications",
        "essential skills",
        "what you bring",
        "what you need",
        "what you'll need",
        "zorunlu nitelikler",
        "teknik gereksinimler",
        "olmazsa olmazlar",
    ),
    "preferred": (
        *HEADINGS["preferred"],
        "bonus points",
        "preferred skills",
        "tercih edilen nitelikler",
        "artı özellikler",
    ),
    "uncertain": ("qualifications", "genel nitelikler", "nitelikler"),
    "background": (
        "responsibilities",
        "about us",
        "our technology stack",
        "tech stack",
        "benefits",
        "job duties",
        "iş tanımı",
        "sorumluluklar",
        "kullandığımız teknolojiler",
        "hakkımızda",
        "yan haklar",
    ),
    "learning": ("training", "training opportunities", "eğitim", "eğitim olanakları"),
}
HEADING_TYPES = {name: kind for kind, names in LIVE_HEADINGS.items() for name in names}
LIVE_HEAD = re.compile(
    r"^\s*(?:[-*•]\s*)?("
    + "|".join(re.escape(name) for name in sorted(HEADING_TYPES, key=len, reverse=True))
    + r")\s*(?::\s*|$)",
    re.I,
)
BREAK = re.compile(
    r"[.!?;](?=\s|$)|,\s*(?:but|however|ancak|fakat)\s+|"
    r"(?:(?<=required)|(?<=preferred)|(?<=zorunludur)|(?<=tercih edilir))"
    r"\s*(?:,\s*|\b(?:and|ve)\b\s+)(?!not\b)",
    re.I,
)
BACKGROUND = re.compile(
    r"^\s*(?:[-*•]\s*)?(?:our (?:company|infrastructure|team|stack)|we (?:use|operate)|"
    r"we (?:plan|aim) to|ekibimiz|şirketimiz|altyapımız|kullanıyoruz|kullandığımız)\b",
    re.I,
)
TRAINING = re.compile(
    r"\b(?:you will learn|we (?:will )?teach|training (?:includes|provided)|"
    r"öğreneceksiniz|eğitimi verilir)\b",
    re.I,
)
MANDATORY = re.compile(
    r"\b(?:requires?|required|must (?:know|have)|essential|strong knowledge of|"
    r"proficiency in|hands[- ]on experience with|experience with either|at least one of|"
    r"bilmesi gereken|zorunludur|zorunlu|gereklidir|en az biri|hakim|hâkim|bilgi sahibi|"
    r"deneyim sahibi)\b",
    re.I,
)
PREFERRED = re.compile(
    r"\b(?:preferred|nice to have|a plus|desirable|bonus points|ideally|tercihen|"
    r"tercih (?:edilir|sebebidir|sebebi)|artı avantaj)\b",
    re.I,
)
NONMANDATORY = re.compile(
    r"\b(?:not (?:required|necessary|mandatory)|no prior|optional|"
    r"gerekli değil(?:dir)?|zorunlu değil(?:dir)?|(?:deneyim )?şartı aranmaz|"
    r"deneyim gerekmemektedir)\b",
    re.I,
)
CANDIDATE_REQUIREMENT = re.compile(
    r"\b(?:candidates? must|you must|(?:required|essential) for this role|"
    r"aday(?:ın|lar)?\s+(?:bilmesi|sahip olması) gereken)\b",
    re.I,
)
WEAK_QUALIFIER = re.compile(r"\b(?:familiarity with|familiar with|aşina|temel bilgi)\b", re.I)
COORDINATOR = re.compile(r"\s*(?P<comma>,)?\s*(?P<word>and|or|veya|ve|ya da|&|/)?\s*[()]?\s*", re.I)
ALT_SUFFIX = re.compile(r"^\s*,?\s*(?:or|veya|ya da)\b", re.I)
ALT_PREFIX = re.compile(r"\b(?:or|veya|ya da)\s*$", re.I)
LIST_END = re.compile(
    r"[\s()]*"
    r"(?:(?:experience|knowledge|skills?|deneyimi|deneyim|bilgisi|yetkinliği)\s*)?"
    r"(?:(?:is|are)\s+)?"
    r"(?:(?:required|preferred|essential|a plus|optional|zorunludur|zorunlu|"
    r"gerekli|tercih edilir|tercih sebebidir|artı avantaj sağlar)(?:\s+but not required)?)?"
    r"[\s()]*",
    re.I,
)
ALTERNATIVE_WORDS = {"or", "veya", "ya da"}


def _sentence_ranges(text):
    section = "unclassified"
    for line in re.finditer(r"[^\n]+", text):
        value = line.group()
        marker = LIVE_HEAD.match(value)
        if marker:
            section = HEADING_TYPES[marker[1].replace("İ", "i").casefold()]
            offset = line.start() + marker.end()
        else:
            offset = line.start()
            if re.match(r"^\s*[\w ]{2,45}:\s*", value) and not (
                MANDATORY.search(value) or PREFERRED.search(value)
            ):
                section = "unclassified"
        category = section
        for delimiter in BREAK.finditer(text, offset, line.end()):
            if offset < delimiter.start():
                yield offset, delimiter.start(), category, bool(marker)
            offset = delimiter.end()
            category = "unclassified"
            marker = None
        if offset < line.end():
            yield offset, line.end(), category, bool(marker)


def _local_category(segment, section):
    if TRAINING.search(segment) or section == "learning":
        return "learning"
    if BACKGROUND.search(segment) or (
        section == "background" and not CANDIDATE_REQUIREMENT.search(segment)
    ):
        return "unclassified"
    negative = NONMANDATORY.search(segment)
    preference = PREFERRED.search(segment)
    mandatory = MANDATORY.search(segment)
    if preference:
        return "uncertain" if mandatory and not negative else "preferred"
    if negative:
        return "not_required"
    if mandatory:
        return "required"
    if WEAK_QUALIFIER.search(segment) and section == "unclassified":
        return "uncertain"
    return "unclassified" if section == "background" else section


def _runs(text, items):
    start = 0
    links = []
    for index in range(1, len(items)):
        gap = text[items[index - 1].evidence.end : items[index].evidence.start]
        separator = COORDINATOR.fullmatch(gap)
        if not separator:
            yield items[start:index], links
            start, links = index, []
        else:
            links.append(((separator["word"] or "").casefold(), bool(separator["comma"]), gap))
    if items:
        yield items[start:], links


def _groupings(text, start, end, items):
    for run, links in _runs(text, items):
        left = run[0].evidence.start
        right = run[-1].evidence.end
        prefix = text[max(start, left - 32) : left]
        suffix = text[right : min(end, right + 32)]
        alternatives = [i for i, (word, _, _) in enumerate(links) if word in ALTERNATIVE_WORDS]
        unresolved = bool(ALT_PREFIX.search(prefix) or ALT_SUFFIX.search(suffix))
        if alternatives:
            supported = (
                not any(word and word not in ALTERNATIVE_WORDS for word, _, _ in links)
                and not any("(" in gap or ")" in gap for _, _, gap in links)
                and (len(alternatives) == len(links) or alternatives == [len(links) - 1])
                and all(word or comma for word, comma, _ in links)
            )
            if supported and not unresolved:
                yield run, False
                continue
            unresolved = True
        elif any(word == "/" for word, _, _ in links):
            unresolved = True
        for mention in run:
            yield (mention,), unresolved


def _unknown_list_labels(text, start, end, mentions):
    parts = []
    for item in mentions:
        parts.append(text[start : item.evidence.start])
        start = item.evidence.end
    parts.append(text[start:end])
    return {
        unknown_label(term)
        for token in re.split(r"[,;]|\b(?:or|and|ve|veya|ya da|ile)\b", " ".join(parts), flags=re.I)
        if re.fullmatch(r"[A-Z][\w.+#-]{1,59}", term := token.strip(" -*•.\t"))
    }


class RequirementInterpreter(ResearchRequirementInterpreter):
    version = "bilingual-2"

    def interpret(self, job: CanonicalJob) -> JobRequirements:
        units, unknown, warnings, supplied, explicit = self.structured_evidence(job)
        text = job.description
        mentions = self.extractor.extract(text).mentions if text else ()
        cursor = 0
        for start, end, section, heading in _sentence_ranges(text):
            segment = text[start:end]
            kind = _local_category(segment, section)
            if text[end : end + 1] == "?" and kind in ("required", "preferred"):
                kind = "uncertain"
            items = []
            while cursor < len(mentions) and mentions[cursor].evidence.start < end:
                mention = mentions[cursor]
                cursor += 1
                if mention.evidence.start >= start:
                    items.append(mention)
            if heading and kind in ("required", "preferred"):
                labels = _unknown_list_labels(text, start, end, items)
                if labels:
                    unknown.update(labels)
                    warnings.add("UNKNOWN_JOB_SKILL")
            listed = bool(items) and bool(LIST_END.fullmatch(text, items[-1].evidence.end, end))
            if listed:
                listed = all(
                    COORDINATOR.fullmatch(text, left.evidence.end, right.evidence.start)
                    for left, right in zip(items, items[1:], strict=False)
                )
            for group, unresolved in _groupings(text, start, end, items):
                names = tuple(dict.fromkeys(item.name for item in group))
                category = kind
                if kind in ("required", "preferred"):
                    if unresolved or not all(
                        self._usable(item, text, start, end, listed) for item in group
                    ):
                        category = "uncertain"
                if category != "unclassified" and any(explicit[n] - {category} for n in names):
                    warnings.add("CONTRADICTORY_REQUIREMENTS")
                if category in supplied or any(explicit[n] for n in names):
                    continue
                units.append(
                    Requirement(
                        category=category,
                        skills=names,
                        source="description",
                        locations=tuple((item.evidence.start, item.evidence.end) for item in group),
                    )
                )
        experience, years, scope, experience_warnings = interpret_experience(
            job, mentions, headings=LIVE_HEADINGS
        )
        warnings.update(experience_warnings)
        return JobRequirements(
            units=self.unique_units(units, warnings),
            unknown=sorted(unknown),
            minimum_years=years,
            experience_scope=scope,
            warnings=sorted(warnings),
            experience=experience,
            interpretation_version=self.version,
        )

    def _usable(self, mention, text, start, end, listed):
        if mention.status == MentionStatus.POSITIVE:
            return True
        if not listed or mention.rule_id != "ambiguous_alias":
            return False
        skill = self.skill_definitions[mention.skill_id]
        left, right = mention.evidence.start, mention.evidence.end
        suffix = text[right : min(end, right + 100)]
        surroundings = text[max(start, left - 100) : left] + " " + suffix
        return not any(
            re.search(r"\b" + re.escape(term) + r"\b", surroundings, re.I)
            for term in skill.nontechnical_terms
        ) and not any(
            re.match(r"\s*" + re.escape(term) + r"\b", suffix, re.I)
            for term in skill.nontechnical_followers
        )
