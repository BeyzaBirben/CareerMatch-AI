import re
import unicodedata
from typing import TYPE_CHECKING

from careermatch.contracts.titles import RoleEvidence, SeniorityEvidence, SeniorityLevel
from careermatch.planning.exceptions import PlanningError

if TYPE_CHECKING:
    from careermatch.planning.role_catalog import RoleCatalog


LEVELS: dict[str, SeniorityLevel] = {
    "intern": "internship",
    "internship": "internship",
    "stajyer": "internship",
    "staj": "internship",
    "junior": "junior",
    "jr": "junior",
    "entry level": "junior",
    "associate": "junior",
    "başlangıç seviyesi": "junior",
    "mid": "mid",
    "mid level": "mid",
    "intermediate": "mid",
    "orta seviye": "mid",
    "senior": "senior",
    "sr": "senior",
    "kıdemli": "senior",
    "staff": "staff",
    "principal": "principal",
    "baş uzman": "principal",
    "lead": "lead",
    "team lead": "lead",
    "lider": "lead",
    "ekip lideri": "lead",
    "manager": "manager",
    "yönetici": "manager",
    "müdür": "manager",
    "müdürü": "manager",
    "director": "director",
    "direktör": "director",
    "direktörü": "director",
}
PREFIX = re.compile(
    r"^("
    + "|".join(map(re.escape, sorted(LEVELS, key=len, reverse=True)))
    + r")(?:\.?(?:\s*/\s*|\s+)|$)"
)
OCCUPATIONAL_SUFFIX = re.compile(
    r"\b(intern|internship|stajyer|manager|yönetici|müdür|müdürü|director|direktör|direktörü"
    r"|lead|team lead|lider|ekip lideri)$"
)
ASSISTANT = re.compile(r"^(?:assistant to|asistanı|administrative assistant)\b")
PROVIDER_LABELS = LEVELS | {
    "entry level, junior": "junior",
    "entry level / junior": "junior",
    "entry level/junior": "junior",
}
LEADERSHIP = {"lead", "manager", "director"}
DECORATION = re.compile(r"\s+(?:[—–|-]|@)\s+|,\s+|\s+\(")
ROLE_MARKER = re.compile(
    r"\b(?:engineer|engineering|developer|analyst|manager|director|lead|recruiter|scientist|"
    r"architect|consultant|officer|specialist|geliştirici(?:si)?|mühendis(?:i)?|analist(?:i)?|"
    r"yönetici(?:si)?|müdür(?:ü)?|direktör(?:ü)?|lider(?:i)?|uzman(?:ı)?)\b"
)
COMPOUND = re.compile(r"\s+(?:and|or|ve|veya|&|\+)\s+|/")
TEAM = re.compile(r"[\w -]{1,65}\b(?:team|ekibi|platform|department)")
LOCATION = re.compile(r"(?:remote|hybrid|onsite|on site|uzaktan|hibrit|location:\s*[\w -]+)")
FAMILY = re.compile(r"(back ?end|front ?end|full stack) software (engineer|developer)")
ALIASES = {
    "front end engineer": "Frontend Engineer",
    "front end developer": "Frontend Developer",
    "back end engineer": "Backend Engineer",
    "back end developer": "Backend Developer",
    "mobil uygulama geliştiricisi": "Mobil Uygulama Geliştirici",
}


def _key(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value).replace("İ", "i").casefold()
    return " ".join(re.sub(r"(?<=\w)[-‐‑](?=\w)", " ", normalized).split())


def _title_parts(title: str) -> tuple[str, str, str]:
    normalized = _key(title)
    separator = DECORATION.search(normalized)
    if separator is None:
        return normalized, "", ""
    return normalized[: separator.start()], separator[0].strip(), normalized[separator.end() :]


def _split_seniority(title: str):
    core, separator, decoration = _title_parts(title)
    if separator == "(" and not decoration.endswith(")"):
        return core, separator, "", None
    suffix = decoration.removesuffix(")") if separator == "(" else decoration
    return core, separator, suffix, LEVELS.get(suffix) if separator != "@" else None


def _title_levels(
    core: str, suffix_level: SeniorityLevel | None
) -> tuple[str, tuple[SeniorityLevel, ...]]:
    remaining = core
    levels = []
    while match := PREFIX.match(remaining):
        levels.append(LEVELS[match[1]])
        remaining = remaining[match.end() :]
    suffix = OCCUPATIONAL_SUFFIX.search(remaining)
    if suffix and not ASSISTANT.match(remaining):
        levels.append(LEVELS[suffix[1]])
        if levels[-1] == "internship":
            remaining = remaining[: suffix.start()].rstrip()
    if suffix_level:
        levels.append(suffix_level)
    return remaining, tuple(dict.fromkeys(levels))


def interpret_seniority(
    title: str, provider_label: str | None, employment_type: str | None = None
) -> SeniorityEvidence:
    core, _, _, suffix_level = _split_seniority(title)
    _, title_levels = _title_levels(core, suffix_level)
    provider = PROVIDER_LABELS.get(_key(provider_label)) if provider_label else None
    employment = "internship" if employment_type == "internship" else None
    evidence = set(title_levels) | ({provider} if provider else set())
    if employment:
        evidence.add(employment)
    sources = [
        label
        for label, known in (
            ("title", title_levels),
            ("provider", provider),
            ("employment_type", employment),
        )
        if known
    ]
    return SeniorityEvidence(
        provider_label=provider_label,
        title_levels=title_levels,
        title_level=title_levels[0] if len(title_levels) == 1 else None,
        provider_level=provider,
        employment_level=employment,
        level=next(iter(evidence)) if len(evidence) == 1 else None,
        status="conflicting" if len(evidence) > 1 else "known" if evidence else "unknown",
        source="multiple" if len(sources) > 1 else sources[0] if sources else None,
    )


def role_observation(
    catalog: "RoleCatalog", title: str, role_id: str | None, status, method, code
) -> RoleEvidence:
    role = catalog.by_id(role_id) if role_id is not None else None
    return RoleEvidence(
        original_title=title,
        role_id=role_id,
        display_name=role.title if role else None,
        display_name_tr=role.title_tr if role else None,
        status=status,
        method=method,
        reason_codes=(code,),
    )


def interpret_role(catalog: "RoleCatalog", title: str) -> RoleEvidence:
    try:
        role = catalog.resolve(title)
    except PlanningError:
        pass
    else:
        return role_observation(catalog, title, role.id, "exact", "catalog", "TITLE_CATALOG_MATCH")

    core, separator, suffix, suffix_level = _split_seniority(title)
    remainder, levels = _title_levels(core, suffix_level)
    status, code = "unknown", "TITLE_UNRECOGNIZED"
    allowed_suffix = (
        not separator
        or suffix_level is not None
        or (
            not ROLE_MARKER.search(suffix)
            and not COMPOUND.search(suffix)
            and (
                (separator in ("|", "@") and re.fullmatch(r"[\w .'-]{1,80}", suffix))
                or TEAM.fullmatch(suffix)
                or LOCATION.fullmatch(suffix)
                or (separator == "," and suffix == "operations")
            )
        )
    )
    if len(levels) > 1 or COMPOUND.search(remainder) or (separator and not allowed_suffix):
        status, code = "ambiguous", "TITLE_UNCERTAIN_SCOPE"
    elif not LEADERSHIP.intersection(levels):
        if family := FAMILY.fullmatch(remainder):
            family_name, occupation = family.groups()
            if family_name != "full stack":
                family_name = family_name.replace(" ", "")
            remainder = f"{family_name} {occupation}"
        remainder = ALIASES.get(remainder, remainder)
        try:
            role = catalog.resolve(remainder)
        except PlanningError:
            pass
        else:
            return role_observation(
                catalog, title, role.id, "normalized", "title_rules", "TITLE_NORMALIZED_MATCH"
            )
    else:
        code = "TITLE_LEADERSHIP_UNMAPPED"
    return role_observation(catalog, title, None, status, "title_rules", code)
