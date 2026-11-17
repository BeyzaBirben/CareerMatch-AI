import pytest

from careermatch.skills import MentionStatus, SkillExtractor, SkillWarning, load_taxonomy

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.fixture(scope="module")
def extractor() -> SkillExtractor:
    return SkillExtractor(load_taxonomy())


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("I used Docker.", "positive"),
        ("Docker ile çalıştım.", "positive"),
        ("I have no experience with Docker.", "negated"),
        ("Docker deneyimim yok.", "negated"),
        ("Docker bilmiyorum.", "negated"),
        ("Docker bilgim bulunmuyor.", "negated"),
        ("Docker is not required.", "negated"),
        ("Docker is unsupported.", "negated"),
        ("Docker is missing.", "negated"),
        ("Docker eksik.", "negated"),
        ("I am learning Docker.", "learning"),
        ("I am interested in learning Docker.", "learning"),
        ("Docker öğreniyorum.", "learning"),
        ("Docker öğrenmek istiyorum.", "learning"),
        ("Maybe Docker would help.", "ambiguous"),
        ("Docker olabilir.", "ambiguous"),
        ("I am not sure about Docker.", "ambiguous"),
        ("Docker?", "ambiguous"),
    ],
)
def test_english_and_turkish_context_statuses(
    extractor: SkillExtractor,
    text: str,
    status: str,
) -> None:
    result = extractor.extract(text)
    assert len(result.mentions) == 1
    assert result.mentions[0].status == MentionStatus(status)
    assert bool(result.detected_skills) == (status == "positive")


def test_negation_stops_at_contrast_and_sentence_boundaries(extractor: SkillExtractor) -> None:
    result = extractor.extract("No Docker experience, but I used Python. Kubernetes öğreniyorum.")
    assert result.detected_skills == ("Python",)
    assert {mention.status for mention in result.mentions} == {
        MentionStatus.POSITIVE,
        MentionStatus.NEGATED,
        MentionStatus.LEARNING,
    }


def test_not_only_is_not_mistaken_for_negation(extractor: SkillExtractor) -> None:
    assert extractor.extract("I used not only Python but also Docker.").detected_skills == (
        "Python",
        "Docker",
    )


def test_conflicting_mentions_are_retained_but_not_auto_included(extractor: SkillExtractor) -> None:
    result = extractor.extract("I used Docker. I have no experience with Docker.")
    assert result.detected_skills == ()
    assert len(result.mentions) == 2
    assert SkillWarning.CONFLICTING_MENTIONS in result.warnings


def test_ordinary_react_is_not_promoted_by_an_unrelated_technical_verb(
    extractor: SkillExtractor,
) -> None:
    result = extractor.extract("I developed a process to react quickly.")
    assert result.detected_skills == ()
    assert result.mentions[0].status == MentionStatus.AMBIGUOUS
