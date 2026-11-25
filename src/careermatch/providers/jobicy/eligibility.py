import re

from careermatch.providers.jobicy.models import FeedListing, GeographyAssessment
from careermatch.providers.selection import key

COUNTRIES = {
    "tr": ("tr", "türkiye", "turkey", "turkiye"),
    "us": ("us", "usa", "u.s.", "u.s.a.", "united states", "united states of america"),
    "gb": ("gb", "uk", "u.k.", "united kingdom", "great britain"),
    "de": ("de", "germany", "deutschland", "almanya"),
    "fr": ("fr", "france", "fransa"),
    "ca": ("ca", "canada", "kanada"),
    "es": ("es", "spain", "ispanya", "españa"),
    "it": ("it", "italy", "italya"),
    "nl": ("nl", "netherlands", "hollanda"),
    "pl": ("pl", "poland", "polonya"),
    "au": ("au", "australia", "avustralya"),
    "in": ("in", "india", "hindistan"),
    "pt": ("pt", "portugal"),
    "ie": ("ie", "ireland"),
    "ae": ("ae", "uae", "united arab emirates"),
}
ALIASES = {alias: country for country, values in COUNTRIES.items() for alias in values}
REGIONS = {
    "emea": {"tr", "gb", "de", "fr", "es", "it", "nl", "pl", "pt", "ie", "ae"},
    "europe": {"gb", "de", "fr", "es", "it", "nl", "pl", "pt", "ie"},
    "eu": {"de", "fr", "es", "it", "nl", "pl", "pt", "ie"},
    "apac": {"au", "in"},
    "north america": {"us", "ca"},
}
WORLDWIDE = {"anywhere", "worldwide", "global", "any location"}
SPLIT = re.compile(r"\s*(?:[,;/|]|\band\b|\bve\b)\s*", re.I)
NAMES = "|".join(re.escape(a) for a in sorted(ALIASES, key=len, reverse=True))
COUNTRY_LIST = rf"(?:{NAMES})(?:\s*(?:,|/|\band\b|\bor\b|\bve\b)\s*(?:{NAMES}))*"
RESTRICTIONS = (
    re.compile(
        rf"\b(?:must (?:be based|be located|live|reside) in|only (?:open to|hiring in)|"
        rf"only (?:candidates|applicants) (?:based|located) in)\s+(?:the\s+)?"
        rf"({COUNTRY_LIST})(?=\s*(?:[.;!\n]|$))",
        re.I,
    ),
    re.compile(
        rf"(?:^|\b(?:remote|location|applicants)\s*[-(:]\s*)(?:the\s+)?"
        rf"({COUNTRY_LIST})[\s-]+only\b",
        re.I | re.M,
    ),
)
RESTRICTION_HINT = re.compile(
    r"\b(?:must (?:be based|be located|live|reside) in|only (?:open to|hiring in)|"
    r"only (?:candidates|applicants) (?:based|located) in|geographic restrictions apply|"
    r"(?:location|remote)\s*[:(-]\s*[^\n]{1,60}\bonly\b)\b",
    re.I,
)


def assess_geography(row: FeedListing, target: str) -> GeographyAssessment:
    desired = key(target)
    country = ALIASES.get(desired)
    location = row.metadata.geography
    pieces = {p for p in SPLIT.split(key(location or "")) if p}
    explicit = {ALIASES[p] for p in pieces if p in ALIASES}
    broad = pieces & (REGIONS.keys() | WORLDWIDE)
    text = key(f"{row.job.title}\n{row.job.description}")
    restrictions = [
        {ALIASES[p] for p in re.split(r"\s*(?:[,/]|\band\b|\bor\b|\bve\b)\s*", match[1])}
        for pattern in RESTRICTIONS
        for match in pattern.finditer(text)
    ]
    reason = "missing_geography" if not pieces else "ambiguous_geography"
    if "CONFLICTING_GEOGRAPHY" in row.warnings:
        return GeographyAssessment(status="unknown", reason="conflicting_geography")
    if restrictions:
        if any(options != restrictions[0] for options in restrictions[1:]) or country is None:
            return GeographyAssessment(status="unknown", reason="conflicting_geography")
        if country in restrictions[0]:
            if explicit and country not in explicit and not broad:
                return GeographyAssessment(status="unknown", reason="conflicting_geography")
            return GeographyAssessment(status="compatible", reason="explicit_restriction")
        if country in explicit and not broad:
            return GeographyAssessment(status="unknown", reason="conflicting_geography")
        return GeographyAssessment(status="incompatible", reason="explicit_restriction")
    if RESTRICTION_HINT.search(text):
        return GeographyAssessment(status="unknown", reason="ambiguous_geography")
    if country and country in explicit:
        return GeographyAssessment(status="compatible", reason="country")
    if (country or desired in REGIONS) and broad & WORLDWIDE and not (pieces - WORLDWIDE):
        return GeographyAssessment(status="compatible", reason="worldwide")
    if not (broad & WORLDWIDE) and (
        (country and any(country in REGIONS[r] for r in broad if r in REGIONS))
        or (desired in REGIONS and desired in pieces)
    ):
        return GeographyAssessment(status="compatible", reason="region")
    if country and explicit and pieces <= ALIASES.keys():
        return GeographyAssessment(status="incompatible", reason="different_country")
    return GeographyAssessment(status="unknown", reason=reason)
