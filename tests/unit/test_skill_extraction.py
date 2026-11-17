import json
from pathlib import Path

import pytest

from careermatch.skills import ExtractionPolicy, SkillExtractionError, SkillExtractor, load_taxonomy

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.fixture(scope="module")
def extractor() -> SkillExtractor:
    return SkillExtractor(load_taxonomy())


def test_development_gold_cases(extractor: SkillExtractor) -> None:
    path = Path(__file__).parents[1] / "fixtures/skills/evaluation.json"
    suite = json.loads(path.read_text("utf-8"))
    for case in suite["cases"]:
        if case["split"] == "development":
            assert set(extractor.extract(case["text"]).detected_skill_ids) == set(
                case["expected"]
            ), case["id"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("JavaScript", {"javascript"}),
        ("Skills: C++, C#", {"cpp", "csharp"}),
        ("SQLAlchemy MySQLExtra mySQLish", set()),
        ("GitHub", {"github"}),
        ("Node.js, NodeJS, Node JS", {"nodejs"}),
        ("ASP.NET Core / .NET Core", {"aspnet", "dotnet"}),
        ("Skills: React Native, React JS", {"react_native", "react"}),
        (
            "GitHub Actions / Microsoft SQL Server / Spring Boot",
            {"github_actions", "sql_server", "spring_boot"},
        ),
        ("Skills: Go, React, C, R", {"go", "react", "c", "r"}),
        ("go to work and react quickly; grade C; the letter R", set()),
        ("python@example.invalid https://example.invalid/Python", set()),
        ("", set()),
        ("Communication and teamwork.", set()),
    ],
)
def test_boundaries_compounds_and_false_positives(
    extractor: SkillExtractor,
    text: str,
    expected: set[str],
) -> None:
    assert set(extractor.extract(text).detected_skill_ids) == expected


def test_repeated_mentions_keep_all_evidence_and_one_canonical_skill(
    extractor: SkillExtractor,
) -> None:
    result = extractor.extract("Python and PYTHON; Python.")
    assert result.detected_skills == ("Python",)
    assert len(result.mentions) == 3


def test_stricter_policy_is_explicit_and_deterministic() -> None:
    engine = SkillExtractor(policy=ExtractionPolicy(require_explicit_usage=True))
    assert engine.extract("Python appears here.").detected_skills == ()
    assert engine.extract("Skills: Python").detected_skills == ("Python",)
    assert engine.extract("I used Python.").detected_skills == ("Python",)


def test_text_and_match_budgets_are_bounded() -> None:
    engine = SkillExtractor(policy=ExtractionPolicy(max_characters=100))
    assert engine.extract("x" * 90).detected_skills == ()
    with pytest.raises(SkillExtractionError):
        engine.extract("x" * 101)
    engine = SkillExtractor(policy=ExtractionPolicy(max_mentions=2))
    with pytest.raises(SkillExtractionError):
        engine.extract("Python Python Python")
    with pytest.raises(SkillExtractionError):
        engine.extract(None)


def test_long_text_with_one_skill_is_supported(extractor: SkillExtractor) -> None:
    result = extractor.extract(("synthetic " * 15000) + "Python")
    assert result.detected_skills == ("Python",)


def test_many_urls_and_lines_do_not_hide_explicit_skills(extractor: SkillExtractor) -> None:
    text = ("https://example.invalid/Python\n" * 100) + "Skills:\nDocker\nPostgres\n"
    assert set(extractor.extract(text).detected_skill_ids) == {"docker", "postgresql"}
