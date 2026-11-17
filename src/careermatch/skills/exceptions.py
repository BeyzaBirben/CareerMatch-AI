from enum import StrEnum


class SkillErrorCode(StrEnum):
    INVALID_TAXONOMY = "INVALID_TAXONOMY"
    TAXONOMY_UNAVAILABLE = "TAXONOMY_UNAVAILABLE"
    UNKNOWN_SKILL = "UNKNOWN_SKILL"
    INVALID_TEXT = "INVALID_TEXT"
    TEXT_NOT_NFC = "TEXT_NOT_NFC"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"
    INVALID_POLICY = "INVALID_POLICY"


MESSAGES = {
    SkillErrorCode.INVALID_TAXONOMY: "The skill taxonomy is invalid or contradictory.",
    SkillErrorCode.TAXONOMY_UNAVAILABLE: "The skill taxonomy could not be loaded.",
    SkillErrorCode.UNKNOWN_SKILL: "The requested alias is not in the skill taxonomy.",
    SkillErrorCode.INVALID_TEXT: "Skill extraction requires normalized text.",
    SkillErrorCode.TEXT_NOT_NFC: "Use NFC input without changing stored evidence offsets.",
    SkillErrorCode.RESOURCE_LIMIT_EXCEEDED: "A skill extraction resource limit was exceeded.",
    SkillErrorCode.INVALID_EVIDENCE: "Skill evidence could not be aligned with source text.",
    SkillErrorCode.INVALID_POLICY: "The skill extraction policy is invalid.",
}


class SkillExtractionError(ValueError):
    def __init__(self, code: SkillErrorCode) -> None:
        self.code = SkillErrorCode(code)
        super().__init__(MESSAGES[self.code])

    def to_public_dict(self) -> dict[str, str]:
        return {"code": self.code.value, "message": MESSAGES[self.code]}


class TaxonomyError(SkillExtractionError):
    pass
