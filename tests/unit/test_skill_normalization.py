import pytest

from careermatch.skills import SkillExtractionError, SkillNormalizer, load_taxonomy

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.fixture(scope="module")
def normalizer() -> SkillNormalizer:
    return SkillNormalizer(load_taxonomy())


@pytest.mark.parametrize(
    ("alias", "canonical"),
    [
        ("JS", "JavaScript"),
        ("Javascript", "JavaScript"),
        (" javascript ", "JavaScript"),
        ("NodeJS", "Node.js"),
        ("Node JS", "Node.js"),
        ("ReactJS", "React"),
        ("React JS", "React"),
        ("Postgres", "PostgreSQL"),
        ("Sklearn", "Scikit-learn"),
        ("MAKİNE ÖĞRENMESİ", "Machine Learning"),
        ("Doğal Dil İşleme", "NLP"),
        ("C", "C"),
        ("C++", "C++"),
        ("C#", "C#"),
        (".NET", ".NET"),
        ("ASP.NET", "ASP.NET"),
        ("React Native", "React Native"),
        ("GitHub", "GitHub"),
    ],
)
def test_explicit_alias_normalization(
    normalizer: SkillNormalizer,
    alias: str,
    canonical: str,
) -> None:
    assert normalizer.normalize(alias) == canonical


def test_normalization_deduplicates_only_identical_canonical_skills(
    normalizer: SkillNormalizer,
) -> None:
    assert normalizer.normalize_many(["JS", "JavaScript", "C", "C++", "C#", "SQL", "Postgres"]) == (
        "JavaScript",
        "C",
        "C++",
        "C#",
        "SQL",
        "PostgreSQL",
    )


@pytest.mark.parametrize("value", ["PRIVATE_SENTINEL@example.invalid", "node", "", "Cplusplus"])
def test_unknown_aliases_are_not_guessed_or_echoed(normalizer: SkillNormalizer, value: str) -> None:
    with pytest.raises(SkillExtractionError) as raised:
        normalizer.normalize(value)
    assert value not in str(raised.value) if value else True
