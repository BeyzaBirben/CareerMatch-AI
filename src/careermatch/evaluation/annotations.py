import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from careermatch.contracts.validation import document_text
from careermatch.evaluation.protocol import Record, distinct
from careermatch.evaluation.reference import FIXTURES, load
from careermatch.matching.hybrid.enhanced import VERSION, catalogs
from careermatch.skills import ExtractionPolicy
from careermatch.skills.matching import SkillMatcher


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Mention(Strict):
    skill: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(gt=0)


class Group(Strict):
    category: Literal[
        "required", "preferred", "uncertain", "unclassified", "learning", "not_required"
    ]
    mentions: list[Mention] = Field(min_length=1)


class Passage(Record):
    language: Literal["en", "tr"]
    groups: list[Group]


class Title(Record):
    primary: str | None
    secondary: list[str]
    specialization: str | None
    seniority: str | None


class Years(Record):
    kind: Literal["general", "preferred", "specific", "alternative", "unknown"]
    minimum: float | None = Field(ge=0, le=99, allow_inf_nan=False)
    maximum: float | None = Field(ge=0, le=99, allow_inf_nan=False)

    @model_validator(mode="after")
    def consistent(self):
        if (self.minimum is None) != (self.kind == "unknown") or (
            self.maximum is not None and (self.minimum is None or self.maximum < self.minimum)
        ):
            raise ValueError("Inconsistent experience bounds")
        return self


class Labels(Strict):
    split: Literal["development", "holdout"]
    requirements: list[Passage] = Field(min_length=1, max_length=2000)
    roles: list[Title] = Field(min_length=1, max_length=2000)
    experience: list[Years] = Field(min_length=1, max_length=2000)


def validate_annotations(raw, split, version=VERSION):
    data = Labels.model_validate(raw)
    if data.split != split:
        raise ValueError("Unexpected annotation split")
    previous = (
        Labels.model_validate(load(FIXTURES / "annotations.json")) if split == "holdout" else None
    )
    taxonomy, catalog = catalogs(version)
    matcher = SkillMatcher(taxonomy)
    for key in ("requirements", "roles", "experience"):
        rows = getattr(data, key)
        if len({r.id for r in rows}) != len(rows) or any(
            not all(v.strip() for v in (r.id, r.family, r.text)) for r in rows
        ):
            raise ValueError("Blank annotation field or duplicate identifier")
        if previous:
            distinct(getattr(previous, key), rows)
    for row in (*data.requirements, *data.experience):
        if document_text(row.text) != row.text:
            raise ValueError("Use NFC, LF and trimmed passage text before assigning offsets")
    alternative = re.compile(r"\s*(?:or|veya|ya da|/)\s*", re.I)
    for row in data.requirements:
        matches = {
            (m.start, m.end): m.skill.name
            for m in matcher.find(row.text, ExtractionPolicy().max_mentions)
        }
        seen = {}
        categories = {}
        for index, group in enumerate(row.groups):
            names = set()
            previous_end = None
            for m in group.mentions:
                span = (m.start, m.end)
                if matches.get(span) != m.skill or span in seen or m.skill in names:
                    raise ValueError("Invalid canonical skill, evidence span or repeated mention")
                if previous_end is not None and not alternative.fullmatch(
                    row.text[previous_end : m.start]
                ):
                    raise ValueError("Expected adjacent explicit alternatives in source order")
                seen[span] = index
                names.add(m.skill)
                previous_end = m.end
                if group.category in ("required", "preferred", "not_required"):
                    if categories.setdefault(m.skill, group.category) != group.category:
                        raise ValueError("Contradictory skill labels; adjudicate the passage")
        ordered = sorted(seen)
        for left, right in zip(ordered, ordered[1:], strict=False):
            if seen[left] != seen[right] and alternative.fullmatch(row.text[left[1] : right[0]]):
                raise ValueError("Keep adjacent explicit alternatives in the same group")
    roles = {r.id for r in catalog.roles}
    for row in data.roles:
        if (row.primary is not None and row.primary not in roles) or (
            set(row.secondary) - roles
            or len(set(row.secondary)) != len(row.secondary)
            or row.primary in row.secondary
            or (row.primary is None and row.secondary)
            or any(v is not None and not v.strip() for v in (row.specialization, row.seniority))
        ):
            raise ValueError("Invalid role annotation")
    return data.model_dump()


def annotations(path, split):
    return validate_annotations(load(path), split)
