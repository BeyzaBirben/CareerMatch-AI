import unicodedata

from careermatch.skills.context import TextContext
from careermatch.skills.evidence import skill_evidence
from careermatch.skills.exceptions import SkillErrorCode, SkillExtractionError
from careermatch.skills.matching import SkillMatcher
from careermatch.skills.models import (
    ExtractionPolicy,
    MentionStatus,
    SkillExtractionResult,
    SkillMention,
    SkillWarning,
)
from careermatch.skills.taxonomy import SkillTaxonomy, load_taxonomy


class SkillExtractor:
    def __init__(
        self,
        taxonomy: SkillTaxonomy | None = None,
        *,
        policy: ExtractionPolicy | None = None,
    ) -> None:
        self.taxonomy = taxonomy if taxonomy is not None else load_taxonomy()
        self.policy = policy if policy is not None else ExtractionPolicy()
        if not isinstance(self.taxonomy, SkillTaxonomy) or not isinstance(
            self.policy, ExtractionPolicy
        ):
            raise SkillExtractionError(SkillErrorCode.INVALID_POLICY)
        self._matcher = SkillMatcher(self.taxonomy)

    def matches(self, clean_text):
        return self._matcher.find(clean_text, self.policy.max_mentions)

    def extract(self, clean_text: str) -> SkillExtractionResult:
        if not isinstance(clean_text, str):
            raise SkillExtractionError(SkillErrorCode.INVALID_TEXT)
        if len(clean_text) > self.policy.max_characters:
            raise SkillExtractionError(SkillErrorCode.RESOURCE_LIMIT_EXCEEDED)
        if not unicodedata.is_normalized("NFC", clean_text):
            raise SkillExtractionError(SkillErrorCode.TEXT_NOT_NFC)
        matches = self.matches(clean_text)
        context = TextContext(clean_text, self.taxonomy, matches)
        mentions = []
        for match in matches:
            expression = clean_text[match.start : match.end]
            decision = context.decide(match, require_usage=self.policy.require_explicit_usage)
            mentions.append(
                SkillMention(
                    skill_id=match.skill.id,
                    name=match.skill.name,
                    category=match.skill.category,
                    matched_expression=expression,
                    evidence=skill_evidence(clean_text, match.start, match.end, expression),
                    status=decision.status,
                    rule_id=decision.rule,
                )
            )
        positive = {
            mention.skill_id for mention in mentions if mention.status == MentionStatus.POSITIVE
        }
        negative = {
            mention.skill_id for mention in mentions if mention.status == MentionStatus.NEGATED
        }
        accepted = positive - negative
        names = {}
        for mention in mentions:
            if mention.skill_id in accepted and mention.status == MentionStatus.POSITIVE:
                names.setdefault(mention.skill_id, mention.name)
        warnings = []
        if any(mention.status != MentionStatus.POSITIVE for mention in mentions):
            warnings.append(SkillWarning.NON_POSITIVE_MENTIONS)
        if positive & negative:
            warnings.append(SkillWarning.CONFLICTING_MENTIONS)
        return SkillExtractionResult(
            taxonomy_version=self.taxonomy.version,
            detected_skills=tuple(names.values()),
            detected_skill_ids=tuple(names),
            mentions=tuple(mentions),
            warnings=tuple(warnings),
        )
