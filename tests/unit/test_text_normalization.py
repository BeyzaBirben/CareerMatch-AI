import unicodedata

import pytest

from careermatch.parsing import normalize_text

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize(
    "skill",
    [
        "C",
        "C++",
        "C#",
        ".NET",
        "Node.js",
        "React.js",
        "ASP.NET",
        "Python",
        "SQL",
        "scikit-learn",
    ],
)
def test_technical_skill_punctuation_is_unchanged(skill: str) -> None:
    assert normalize_text("  " + skill + "  ") == skill


def test_turkish_characters_and_nfc_are_preserved() -> None:
    text = "İı ğşöüç Eğitim Bilgisayar Mühendisliği"
    assert normalize_text(unicodedata.normalize("NFD", text)) == text


def test_lines_sections_and_spacing_are_preserved() -> None:
    assert normalize_text(
        " Eğitim\r\n  Bilgisayar   Mühendisliği\r\n\r\n\r\nTeknik\tYetenekler\n C++  C#  .NET "
    ) == ("Eğitim\nBilgisayar Mühendisliği\n\nTeknik Yetenekler\nC++ C# .NET")


def test_invalid_controls_and_zero_width_artifacts_are_removed() -> None:
    assert normalize_text("\ufeffPython\x00\x01\u200b\tSQL\fDeneyim") == "Python SQL\n\nDeneyim"


@pytest.mark.parametrize("value", ["", " ", "\r\n\t\x00"])
def test_empty_text_is_safe(value: str) -> None:
    assert normalize_text(value) == ""


def test_normalization_is_idempotent() -> None:
    value = "İstanbul\r\n\r\nPython   SQL\tC++"
    assert normalize_text(normalize_text(value)) == normalize_text(value)
