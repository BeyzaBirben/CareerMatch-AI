import unicodedata

import pytest

from careermatch.parsing import normalize_text
from careermatch.skills import SkillExtractionError, SkillExtractor
from careermatch.skills.evidence import skill_evidence

pytestmark = pytest.mark.usefixtures("offline_network")


def test_unicode_offsets_reference_exact_original_text() -> None:
    text = "İstanbul ı ğşöüç\nSkills: JS, Node  JS, .NET, C++\nPython ve PYTHON"
    result = SkillExtractor().extract(text)
    for mention in result.mentions:
        span = mention.evidence
        assert text[span.start : span.end] == mention.matched_expression
        assert span.field == "skill"
    node = next(mention for mention in result.mentions if mention.skill_id == "nodejs")
    assert node.matched_expression == "Node  JS"
    assert node.evidence.start == text.index("Node")


def test_evidence_never_overlaps_after_explicit_suppression() -> None:
    text = "Skills: React Native, React JS, SQL Server, GitHub Actions"
    result = SkillExtractor().extract(text)
    spans = [mention.evidence for mention in result.mentions]
    assert all(left.end <= right.start for left, right in zip(spans, spans[1:], strict=False))


def test_non_nfc_text_is_rejected_without_silent_offset_changes() -> None:
    value = unicodedata.normalize("NFD", "Makine Öğrenmesi Python")
    with pytest.raises(SkillExtractionError):
        SkillExtractor().extract(value)
    normalized = normalize_text(value)
    result = SkillExtractor().extract(normalized)
    assert set(result.detected_skill_ids) == {"machine_learning", "python"}
    for mention in result.mentions:
        assert (
            normalized[mention.evidence.start : mention.evidence.end] == mention.matched_expression
        )


@pytest.mark.parametrize(
    ("start", "end", "expression"),
    [
        (-1, 2, "Py"),
        (0, 100, "Python"),
        (1, 1, ""),
        (0, 6, "PRIVATE_SENTINEL"),
    ],
)
def test_invalid_evidence_is_rejected_safely(start: int, end: int, expression: str) -> None:
    with pytest.raises(SkillExtractionError) as raised:
        skill_evidence("Python", start, end, expression)
    assert "PRIVATE_SENTINEL" not in str(raised.value)
