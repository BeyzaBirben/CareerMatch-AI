from careermatch.schemas import EvidenceSpan
from careermatch.skills.exceptions import SkillErrorCode, SkillExtractionError


def skill_evidence(text: str, start: int, end: int, expression: str) -> EvidenceSpan:
    if (
        type(start) is not int
        or type(end) is not int
        or start < 0
        or end <= start
        or end > len(text)
        or text[start:end] != expression
    ):
        raise SkillExtractionError(SkillErrorCode.INVALID_EVIDENCE)
    return EvidenceSpan(field="skill", start=start, end=end)
