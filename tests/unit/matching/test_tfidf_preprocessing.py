import unicodedata

import pytest
from sklearn.feature_extraction.text import TfidfVectorizer

from careermatch.matching import MatchingError, TechnicalTokenizer, prepare_text


@pytest.mark.parametrize(
    ("value", "tokens"),
    [
        ("Python FastAPI REST APIs", ["python", "fastapi", "rest", "apis"]),
        (
            "C C++ C# .NET Node.js React.js ASP.NET PostgreSQL Scikit-learn",
            [
                "c",
                "c++",
                "c#",
                ".net",
                "node.js",
                "react.js",
                "asp.net",
                "postgresql",
                "scikit-learn",
            ],
        ),
        ("Java JavaScript React React Native", ["java", "javascript", "react", "react_native"]),
        ("Python Python python", ["python", "python", "python"]),
        ("  Python\tFastAPI\n PostgreSQL  ", ["python", "fastapi", "postgresql"]),
        ("Geliştirici ışık İstanbul", ["geliştirici", "ışık", "istanbul"]),
        ("I İ ı i", ["i", "i", "ı", "i"]),
        ("", []),
        ("... 12345", []),
        ("x" * 81, []),
    ],
)
def test_technical_and_unicode_tokenization(value, tokens):
    assert TechnicalTokenizer()(value) == tokens


def test_turkish_case_policy_is_explicit():
    assert TechnicalTokenizer("turkish")("I İ ı i IŞIK İŞ") == ["ı", "i", "ı", "i", "ışık", "iş"]
    assert TechnicalTokenizer()("API") == ["api"]


def test_unicode_nfc_and_whitespace_are_consistent():
    value = unicodedata.normalize("NFD", "İş Geliştirme  ışık")
    prepared = prepare_text(value)
    assert unicodedata.is_normalized("NFC", prepared)
    assert prepared == "iş geliştirme ışık"


def test_contacts_and_control_characters_are_not_tokens():
    tokens = TechnicalTokenizer()(
        "PRIVATE Person private@example.invalid https://example.invalid +90 555 000 0000\x00 Python"
    )
    assert "python" in tokens
    assert not {"private@example.invalid", "example.invalid", "555", "000", "0000"} & set(tokens)


@pytest.mark.parametrize("value", [None, 123, b"Python", ["Python"]])
def test_invalid_text_is_safe(value):
    with pytest.raises(MatchingError):
        prepare_text(value)


def test_default_sklearn_tokenizer_loses_technical_distinctions():
    standard = TfidfVectorizer().build_analyzer()("C C++ C# .NET Node.js React Native")
    controlled = TechnicalTokenizer()("C C++ C# .NET Node.js React Native")
    assert "c++" not in standard and "c#" not in standard
    assert "node.js" not in standard and ".net" not in standard
    assert {"c", "c++", "c#", ".net", "node.js", "react_native"} <= set(controlled)
