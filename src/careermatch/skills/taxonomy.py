import json
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, ValidationError, model_validator
from pydantic_core import PydanticCustomError

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import Text, TextList
from careermatch.skills.exceptions import SkillErrorCode, TaxonomyError
from careermatch.skills.models import SkillCategory
from careermatch.skills.normalization import alias_key, alias_pattern

DEFAULT_TAXONOMY = Path(__file__).resolve().parents[3] / "configs/skills_taxonomy.json"


class LanguageVariant(ContractModel):
    language: Literal["tr", "en"]
    aliases: TextList = Field(min_length=1, max_length=16)


class SkillDefinition(ContractModel):
    id: Text = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    name: Text = Field(max_length=80)
    category: SkillCategory
    aliases: TextList = Field(min_length=1, max_length=32)
    language_variants: tuple[LanguageVariant, ...] = ()
    restricted_aliases: TextList = ()
    case_sensitive_aliases: TextList = ()
    context_terms: TextList = ()
    suppresses: TextList = ()
    nontechnical_followers: TextList = ()
    nontechnical_terms: TextList = ()

    @property
    def all_aliases(self) -> tuple[str, ...]:
        values = [
            *self.aliases,
            *(alias for variant in self.language_variants for alias in variant.aliases),
        ]
        return tuple(dict((alias_key(alias), alias) for alias in values).values())

    @model_validator(mode="after")
    def validate_alias_rules(self) -> Self:
        keys = {alias_key(alias) for alias in self.all_aliases}
        if alias_key(self.name) not in keys:
            raise PydanticCustomError("taxonomy_alias", "Include the canonical name as an alias.")
        if len(self.all_aliases) > 48:
            raise PydanticCustomError("taxonomy_alias", "Too many aliases.")
        for alias in (*self.all_aliases, *self.context_terms):
            if len(alias) > 80 or "@" in alias or "://" in alias:
                raise PydanticCustomError("taxonomy_alias", "Invalid technical alias.")
        if (
            not {
                alias_key(alias)
                for alias in (*self.restricted_aliases, *self.case_sensitive_aliases)
            }
            <= keys
        ):
            raise PydanticCustomError("taxonomy_alias", "Restriction references an unknown alias.")
        if self.restricted_aliases and not self.context_terms:
            raise PydanticCustomError(
                "taxonomy_alias", "Restricted aliases need technical context terms."
            )
        return self


class SkillTaxonomy(ContractModel):
    version: Text = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    skill_headings: TextList
    section_headings: TextList
    skills: tuple[SkillDefinition, ...] = Field(min_length=1, max_length=120)

    @model_validator(mode="after")
    def validate_integrity(self) -> Self:
        definitions = {skill.id: skill for skill in self.skills}
        if len(definitions) != len(self.skills):
            raise PydanticCustomError("taxonomy_duplicate", "Duplicate skill IDs.")
        if len({alias_key(skill.name) for skill in self.skills}) != len(self.skills):
            raise PydanticCustomError("taxonomy_duplicate", "Duplicate canonical names.")
        owners: dict[str, str] = {}
        for skill in self.skills:
            for alias in skill.all_aliases:
                key = alias_key(alias)
                if key in owners and owners[key] != skill.id:
                    raise PydanticCustomError(
                        "taxonomy_collision", "Alias assigned to multiple skills."
                    )
                owners[key] = skill.id
            if not set(skill.suppresses) <= definitions.keys() or skill.id in skill.suppresses:
                raise PydanticCustomError("taxonomy_rule", "Invalid suppression target.")
        visited: set[str] = set()
        active: set[str] = set()

        def visit(identifier: str) -> None:
            if identifier in active:
                raise PydanticCustomError("taxonomy_cycle", "Cyclic suppression rule.")
            if identifier in visited:
                return
            active.add(identifier)
            for suppressed in definitions[identifier].suppresses:
                visit(suppressed)
            active.remove(identifier)
            visited.add(identifier)

        for identifier in definitions:
            visit(identifier)
        aliases = [
            (alias, skill.id, alias_pattern(alias))
            for skill in self.skills
            for alias in skill.all_aliases
        ]
        for _alias, owner, pattern in aliases:
            for expression, other, _ in aliases:
                if owner == other:
                    continue
                matched = pattern.search(expression)
                if matched is None:
                    continue
                if matched.span() == (0, len(expression)):
                    raise PydanticCustomError(
                        "taxonomy_collision", "Case-equivalent alias collision."
                    )
                if owner not in definitions[other].suppresses:
                    raise PydanticCustomError(
                        "taxonomy_overlap", "Declare an explicit overlap rule."
                    )
        return self


def load_taxonomy(path: Path | None = None) -> SkillTaxonomy:
    source = Path(path) if path is not None else DEFAULT_TAXONOMY
    try:
        if source.stat().st_size > 256 * 1024:
            raise TaxonomyError(SkillErrorCode.INVALID_TAXONOMY)
        payload = json.loads(source.read_text(encoding="utf-8"))
        return SkillTaxonomy.model_validate(payload)
    except TaxonomyError:
        raise
    except (OSError, UnicodeError):
        raise TaxonomyError(SkillErrorCode.TAXONOMY_UNAVAILABLE) from None
    except (ValueError, ValidationError, TypeError, RecursionError):
        raise TaxonomyError(SkillErrorCode.INVALID_TAXONOMY) from None
