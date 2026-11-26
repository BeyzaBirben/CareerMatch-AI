from collections.abc import Sequence

from pydantic import ValidationError

from careermatch.schemas import CandidateProfile
from careermatch.skills.exceptions import SkillErrorCode, SkillExtractionError
from careermatch.skills.extractor import SkillExtractor
from careermatch.skills.models import MentionStatus, SkillExtractionResult


def validated_profile_data(profile: CandidateProfile) -> dict[str, object]:
    try:
        validated = CandidateProfile.model_validate(profile)
        return {name: getattr(validated, name) for name in CandidateProfile.model_fields}
    except (ValidationError, TypeError, AttributeError):
        raise SkillExtractionError(SkillErrorCode.INVALID_TEXT) from None


def enrich_candidate_skills(
    profile: CandidateProfile,
    *,
    extractor: SkillExtractor | None = None,
) -> CandidateProfile:
    enriched, _ = extract_profile_skills(profile, extractor=extractor)
    return enriched


def extract_profile_skills(
    profile: CandidateProfile, *, extractor: SkillExtractor | None = None
) -> tuple[CandidateProfile, SkillExtractionResult]:
    data = validated_profile_data(profile)
    engine = extractor if extractor is not None else SkillExtractor()
    result = engine.extract(data["clean_text"])
    accepted = set(result.detected_skill_ids)
    spans = list(data["evidence_spans"] or ())
    spans.extend(
        mention.evidence
        for mention in result.mentions
        if mention.status == MentionStatus.POSITIVE and mention.skill_id in accepted
    )
    unique = {(span.field, span.start, span.end): span for span in spans}
    data["detected_skills"] = result.detected_skills
    data["evidence_spans"] = (
        tuple(sorted(unique.values(), key=lambda span: (span.start, span.end, span.field))) or None
    )
    data["extraction_warnings"] = tuple(
        dict.fromkeys(
            (*data["extraction_warnings"], *(warning.value for warning in result.warnings))
        )
    )
    try:
        return CandidateProfile.model_validate(data), result
    except ValidationError:
        raise SkillExtractionError(SkillErrorCode.INVALID_EVIDENCE) from None


def confirm_candidate_skills(
    profile: CandidateProfile,
    skills: Sequence[str],
) -> CandidateProfile:
    if not isinstance(skills, (list, tuple)):
        raise SkillExtractionError(SkillErrorCode.UNKNOWN_SKILL)
    data = validated_profile_data(profile)
    data["confirmed_skills"] = skills
    try:
        return CandidateProfile.model_validate(data)
    except ValidationError:
        raise SkillExtractionError(SkillErrorCode.UNKNOWN_SKILL) from None
