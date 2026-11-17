import json
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import OptionalText, Text, TextList
from careermatch.planning.exceptions import PlanningError, PlanningErrorCode
from careermatch.planning.validation import Identifier, bounded_terms
from careermatch.skills import SkillNormalizer, SkillTaxonomy, load_taxonomy
from careermatch.skills.normalization import alias_key, alias_pattern

DEFAULT_ROLE_CATALOG = Path(__file__).resolve().parents[3] / "configs/job_roles.json"


class RoleCategory(StrEnum):
    BACKEND = "backend"
    FRONTEND = "frontend"
    FULLSTACK = "fullstack"
    GENERAL = "general"
    MOBILE = "mobile"
    DATA = "data"
    AI = "ai"
    INFRASTRUCTURE = "infrastructure"
    QUALITY = "quality"
    DATABASE = "database"


class CoreSkillGroup(ContractModel):
    id: Identifier
    skill_ids: tuple[Identifier, ...] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def unique_skills(self) -> Self:
        if len(set(self.skill_ids)) != len(self.skill_ids):
            raise PydanticCustomError("role_group", "Repeated alternative skill.")
        return self


class RoleDefinition(ContractModel):
    id: Identifier
    version: Text = Field(pattern=r"^1\.[0-9]+\.[0-9]+$")
    title: Text = Field(max_length=80)
    title_tr: OptionalText = None
    category: RoleCategory
    title_variants: TextList = Field(max_length=12)
    core_groups: tuple[CoreSkillGroup, ...] = Field(min_length=1, max_length=4)
    supporting_skills: tuple[Identifier, ...] = Field(default=(), max_length=25)
    related_roles: tuple[Identifier, ...] = ()
    equivalent_to: Identifier | None = None
    explanation_codes: TextList

    @property
    def all_titles(self) -> tuple[str, ...]:
        return (self.title, *((self.title_tr,) if self.title_tr else ()), *self.title_variants)

    def title_for(self, language: str) -> str:
        return self.title_tr if language == "tr" and self.title_tr is not None else self.title

    @field_validator("title_variants", mode="before")
    @classmethod
    def check_variants(cls, values: object) -> object:
        bounded_terms(values, 12)
        if values is None or len({alias_key(value) for value in values}) != len(values):
            raise PydanticCustomError("role_alias", "Duplicate title variant.")
        return values

    @model_validator(mode="after")
    def check_definition(self) -> Self:
        if len({alias_key(title) for title in self.all_titles}) != len(self.all_titles):
            raise PydanticCustomError("role_alias", "Duplicate title or variant.")
        if len({group.id for group in self.core_groups}) != len(self.core_groups):
            raise PydanticCustomError("role_group", "Duplicate core group.")
        if len(set(self.supporting_skills)) != len(self.supporting_skills) or len(
            set(self.related_roles)
        ) != len(self.related_roles):
            raise PydanticCustomError("role_duplicate", "Duplicate role signal.")
        core = {skill for group in self.core_groups for skill in group.skill_ids}
        if core & set(self.supporting_skills):
            raise PydanticCustomError(
                "role_signal", "Core and supporting signals must be distinct."
            )
        if any("@" in title or "://" in title or len(title) > 80 for title in self.all_titles):
            raise PydanticCustomError("role_alias", "Invalid controlled role title.")
        return self


class RoleCatalog(ContractModel):
    version: Text = Field(pattern=r"^1\.[0-9]+\.[0-9]+$")
    taxonomy_version: Text
    roles: tuple[RoleDefinition, ...] = Field(min_length=1, max_length=30)

    def by_id(self, identifier: str) -> RoleDefinition:
        for role in self.roles:
            if role.id == identifier:
                return role
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)

    def canonical_id(self, identifier: str) -> str:
        role = self.by_id(identifier)
        while role.equivalent_to is not None:
            role = self.by_id(role.equivalent_to)
        return role.id

    def resolve(self, value: str) -> RoleDefinition:
        if not isinstance(value, str) or not value.strip() or len(value) > 120:
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
        for role in self.roles:
            if value == role.id or any(
                alias_pattern(title).fullmatch(value.strip()) for title in role.all_titles
            ):
                return self.by_id(self.canonical_id(role.id))
        raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)

    @model_validator(mode="after")
    def check_catalog(self) -> Self:
        roles = {role.id: role for role in self.roles}
        if len(roles) != len(self.roles):
            raise PydanticCustomError("role_duplicate", "Duplicate role identifier.")
        titles = []
        for role in self.roles:
            if role.version != self.version:
                raise PydanticCustomError("role_version", "Role version differs from catalog.")
            if role.id in role.related_roles or not set(role.related_roles) <= roles.keys():
                raise PydanticCustomError("role_relation", "Unknown or self-related role.")
            for other in role.related_roles:
                if role.id not in roles[other].related_roles:
                    raise PydanticCustomError("role_relation", "Related roles must be symmetric.")
            if role.equivalent_to is not None:
                if role.equivalent_to not in roles or role.equivalent_to == role.id:
                    raise PydanticCustomError("role_relation", "Invalid equivalence target.")
                target = roles[role.equivalent_to]
                groups = {frozenset(group.skill_ids) for group in role.core_groups}
                target_groups = {frozenset(group.skill_ids) for group in target.core_groups}
                if role.category != target.category or groups != target_groups:
                    raise PydanticCustomError("role_relation", "Contradictory role equivalence.")
            seen = set()
            cursor = role
            while cursor.equivalent_to is not None:
                if cursor.id in seen or cursor.equivalent_to not in roles:
                    raise PydanticCustomError("role_cycle", "Invalid role equivalence chain.")
                seen.add(cursor.id)
                cursor = roles[cursor.equivalent_to]
            for title in role.all_titles:
                if any(pattern.fullmatch(title) for pattern in titles):
                    raise PydanticCustomError("role_alias", "Ambiguous or duplicate role title.")
                titles.append(alias_pattern(title))
        return self

    def validate_taxonomy(self, taxonomy: SkillTaxonomy) -> None:
        if self.taxonomy_version != taxonomy.version:
            raise PlanningError(PlanningErrorCode.VERSION_MISMATCH)
        known = {skill.id for skill in taxonomy.skills}
        for role in self.roles:
            referenced = {skill for group in role.core_groups for skill in group.skill_ids}
            referenced.update(role.supporting_skills)
            if not referenced <= known:
                raise PlanningError(PlanningErrorCode.INVALID_CATALOG)


def resolve_skill(value: str, taxonomy: SkillTaxonomy, normalizer: SkillNormalizer) -> str:
    if value in {skill.id for skill in taxonomy.skills}:
        return value
    return normalizer.identify(value).id


def load_role_catalog(
    path: Path | None = None,
    *,
    taxonomy: SkillTaxonomy | None = None,
) -> RoleCatalog:
    try:
        source = Path(path) if path is not None else DEFAULT_ROLE_CATALOG
        if source.stat().st_size > 256 * 1024:
            raise PlanningError(PlanningErrorCode.INVALID_CATALOG)
        catalog = RoleCatalog.model_validate(json.loads(source.read_text("utf-8")))
        catalog.validate_taxonomy(taxonomy if taxonomy is not None else load_taxonomy())
        return catalog
    except PlanningError:
        raise
    except (OSError, UnicodeError):
        raise PlanningError(PlanningErrorCode.CATALOG_UNAVAILABLE) from None
    except (ValueError, TypeError, ValidationError, RecursionError, KeyError):
        raise PlanningError(PlanningErrorCode.INVALID_CATALOG) from None
