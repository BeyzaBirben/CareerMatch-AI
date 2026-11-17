from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field, SerializationInfo, SerializerFunctionWrapHandler, model_serializer

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import Text
from careermatch.schemas import EvidenceSpan
from careermatch.skills.exceptions import SkillErrorCode, SkillExtractionError


class SkillCategory(StrEnum):
    PROGRAMMING_LANGUAGE = "programming_language"
    WEB_DEVELOPMENT = "web_development"
    DATABASE = "database"
    DATA_SCIENCE = "data_science"
    DEVOPS_CLOUD = "devops_cloud"
    SOFTWARE_ENGINEERING = "software_engineering"
    MOBILE_VISION = "mobile_vision"


class MentionStatus(StrEnum):
    POSITIVE = "positive"
    NEGATED = "negated"
    LEARNING = "learning"
    AMBIGUOUS = "ambiguous"


class SkillWarning(StrEnum):
    NON_POSITIVE_MENTIONS = "NON_POSITIVE_SKILL_MENTIONS"
    CONFLICTING_MENTIONS = "CONFLICTING_SKILL_MENTIONS"


@dataclass(frozen=True)
class ExtractionPolicy:
    require_explicit_usage: bool = False
    max_characters: int = 200_000
    max_mentions: int = 2_000

    def __post_init__(self) -> None:
        if (
            type(self.require_explicit_usage) is not bool
            or type(self.max_characters) is not int
            or not 1 <= self.max_characters <= 1_000_000
            or type(self.max_mentions) is not int
            or not 1 <= self.max_mentions <= 10_000
        ):
            raise SkillExtractionError(SkillErrorCode.INVALID_POLICY)


class SkillMention(ContractModel):
    skill_id: Text
    name: Text
    category: SkillCategory
    matched_expression: str = Field(min_length=1, strict=True, repr=False)
    evidence: EvidenceSpan
    status: MentionStatus
    rule_id: Literal[
        "explicit_mention",
        "technical_usage",
        "skill_list",
        "negated_context",
        "learning_context",
        "uncertain_context",
        "ambiguous_alias",
        "usage_required",
    ]
    extraction_method: Literal["taxonomy_regex_v1"] = "taxonomy_regex_v1"

    @model_serializer(mode="wrap")
    def serialize_mention(
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> dict[str, Any]:
        result = handler(self)
        if isinstance(info.context, dict) and info.context.get("include_sensitive") is True:
            return result
        return {key: value for key, value in result.items() if key != "matched_expression"}


class SkillExtractionResult(ContractModel):
    taxonomy_version: Text
    detected_skills: tuple[str, ...] = ()
    detected_skill_ids: tuple[str, ...] = ()
    mentions: tuple[SkillMention, ...] = Field(default=(), repr=False)
    warnings: tuple[SkillWarning, ...] = ()
