import re
from dataclasses import dataclass

from careermatch.matching.hybrid.ranking import HybridRanker
from careermatch.matching.hybrid.requirements import HEADINGS, ResearchRequirementInterpreter
from careermatch.planning import PlanningError, RoleCatalog, load_role_catalog
from careermatch.planning.title_evidence import role_observation
from careermatch.skills import SkillExtractor, SkillTaxonomy, load_taxonomy

VERSION = "experimental-1.1.0"
HEADERS = {
    "required": (
        *HEADINGS["required"],
        "required qualifications",
        "essential skills",
        "what you bring",
        "what you'll bring",
        "what you'll need",
        "what we're looking for",
        "genel nitelikler",
        "gerekli beceriler",
        "zorunlu gereksinimler",
        "adayda aranan özellikler",
    ),
    "preferred": (
        *HEADINGS["preferred"],
        "bonus points",
        "tercih edilen nitelikler",
        "artı nitelikler",
    ),
    "uncertain": (
        "required and preferred skills",
        "zorunlu ve tercih edilen nitelikler",
        "qualifications",
    ),
    "learning": ("training", "onboarding", "eğitim olanakları"),
    "unclassified": (
        "responsibilities",
        "what you'll do",
        "benefits",
        "yan haklar",
        "görevler",
        "about us",
    ),
}
WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "bir": 1,
    "iki": 2,
    "üç": 3,
    "dört": 4,
    "beş": 5,
}
NUM = r"(?:\d{1,2}|" + "|".join(WORDS) + ")"
YEARS = re.compile(
    rf"\b({NUM})(?:\s*(?:[-–—]|to|ile)\s*({NUM}))?\+?\s*(?:years?|yıl(?:lık)?)\b", re.I
)
CONTACT = re.compile(
    r"^\s*(?:name|full name|ad soyad|adı soyadı|email|e-posta|phone|telefon|"
    r"linkedin|contact link)\s*:\s*",
    re.I,
)
SENIOR = re.compile(r"^(senior|junior|staff|lead|principal|kıdemli)\s+", re.I)


def catalogs(version=VERSION):
    base = load_taxonomy()
    raw = base.model_dump()
    raw["version"] = "1.1.0"
    raw["skills"] = [
        *raw["skills"],
        dict(
            id="playwright",
            name="Playwright",
            category="software_engineering",
            aliases=["Playwright"],
            case_sensitive_aliases=["Playwright"],
        ),
    ]
    if version == "experimental-1.2.0":
        raw["version"] = "1.2.0"
        raw["skills"].extend(
            [
                dict(
                    id="haskell",
                    name="Haskell",
                    category="programming_language",
                    aliases=["Haskell"],
                ),
                dict(
                    id="opentelemetry",
                    name="OpenTelemetry",
                    category="devops_cloud",
                    aliases=["OpenTelemetry", "OTel"],
                    case_sensitive_aliases=["OTel"],
                ),
            ]
        )
    elif version != VERSION:
        raise ValueError("Unknown experimental taxonomy")
    taxonomy = SkillTaxonomy.model_validate(raw)
    roles = load_role_catalog(taxonomy=base).model_dump()
    roles.update(version="1.1.0", taxonomy_version=taxonomy.version)
    for role in roles["roles"]:
        role["version"] = roles["version"]
        if role["id"] == "backend_developer":
            role["title_variants"] = (*role["title_variants"], "Backend Software Engineer")
    catalog = RoleCatalog.model_validate(roles)
    catalog.validate_taxonomy(taxonomy)
    return taxonomy, catalog


def matching_text(text: str) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        label = CONTACT.match(line)
        if label is None:
            return "\n".join(lines[index:]).strip()
        value = line[label.end() :].strip()
        if not re.fullmatch(r"[\w .+'’@:/()\-]{1,120}", value) or len(value.split()) > 6:
            return "\n".join(lines[index:]).strip()
    return ""


def title_info(catalog, title):
    match = SENIOR.match(title)
    stripped = title[match.end() :] if match else title
    parts = re.split(r"\s+[—–-]\s+", stripped, maxsplit=1)
    specialty = parts[1] if len(parts) > 1 else None
    name = parts[0]
    if specialty and specialty.casefold() not in ("storage", "backend leaning"):
        return None, specialty, match[1] if match else None
    if name.casefold() == "full-stack engineer":
        name = "Full Stack Developer"
    try:
        role = catalog.resolve(name).id
    except PlanningError:
        role = None
    return role, specialty, match[1] if match else None


@dataclass(frozen=True)
class Experience:
    kind: str = "unknown"
    minimum: float | None = None
    maximum: float | None = None


def experience(text, extractor):
    found = set()
    for clause in re.split(r"[.;\n]", text):
        for match in YEARS.finditer(clause):
            if re.search(
                r"\b(?:up to|at most|en fazla|our founder|our team has|ekibimiz)\b", clause, re.I
            ):
                continue
            if not re.search(r"\b(experience|deneyim(?:i)?|tecrübe(?:si)?)\b", clause, re.I):
                continue
            bounds = [
                float(n) if n.isdigit() else float(WORDS[n.lower()]) for n in match.groups() if n
            ]
            if len(bounds) == 2 and bounds[0] > bounds[1]:
                return Experience()
            if re.search(r"\b(?:or|veya|equivalent|eşdeğer)\b", clause, re.I):
                kind = "alternative"
            elif re.search(r"\b(?:preferred|tercihen|tercih|bonus|plus)\b", clause, re.I):
                kind = "preferred"
            elif extractor.extract(clause).mentions:
                kind = "specific"
            else:
                kind = "general"
            found.add(Experience(kind, bounds[0], bounds[1] if len(bounds) == 2 else None))
    return found.pop() if len(found) == 1 else Experience()


class EnhancedInterpreter(ResearchRequirementInterpreter):
    experience = staticmethod(experience)
    headings = HEADERS
    heading_pattern = re.compile(
        r"^\s*[-*•]?\s*("
        + "|".join(
            re.escape(h) for hs in HEADERS.values() for h in sorted(hs, key=len, reverse=True)
        )
        + r")\s*(?::\s*|$)",
        re.I,
    )

    def clause_category(self, segment, category):
        if re.search(
            r",[^.;\n]*\b(?:or (?:an? )?(?:equivalent|comparable)|veya eşdeğer)\b", segment, re.I
        ):
            return "uncertain"
        if category in ("not_required", "uncertain"):
            return category
        if re.search(r"\b(?:you will learn|öğreneceksiniz|training includes)\b", segment, re.I):
            return "learning"
        if re.search(r"\b(?:is a plus|tercihen|bonus points)\b", segment, re.I):
            return "preferred"
        if re.search(r"\b(?:are essential|is essential|bilgisi gerekli)\b", segment, re.I):
            return "required"
        return category

    def interpret(self, job):
        result = super().interpret(job)
        observed = self.experience(job.description, self.extractor)
        years = job.years_required
        scope = "general" if years is not None else "uncertain"
        if observed.kind == "general":
            if years is None or years == observed.minimum:
                years, scope = observed.minimum, "general"
            else:
                years, scope = None, "uncertain"
        elif observed.kind == "specific" and years is None:
            years, scope = observed.minimum, "specific"
        return result.model_copy(update={"minimum_years": years, "experience_scope": scope})


class EnhancedRanker(HybridRanker):
    version = VERSION
    interpreter_type = EnhancedInterpreter
    extractor_type = SkillExtractor

    def __init__(
        self,
        tfidf_baseline,
        semantic_encoder,
        config=None,
        *,
        interpretation_cache=None,
    ):
        super().__init__(
            tfidf_baseline,
            semantic_encoder,
            config,
            interpretation_cache=interpretation_cache,
        )
        taxonomy, self.catalog = catalogs(self.version)
        self.extractor = self.extractor_type(taxonomy)
        self.interpreter = self.interpreter_type(self.extractor)

    def evidence_input(self, candidate):
        return candidate.model_copy(update={"evidence_spans": ()})

    def role_for(self, title):
        return title_info(self.catalog, title)[0]

    def interpret_job_role(self, title):
        role_id = self.role_for(title)
        return role_observation(
            self.catalog, title, role_id, "normalized" if role_id else "unknown",
            "experimental_title_rules",
            "TITLE_EXPERIMENTAL_MATCH" if role_id else "TITLE_UNRECOGNIZED",
        )

    def retrieval_input(self, candidate):
        return matching_text(candidate.clean_text)
