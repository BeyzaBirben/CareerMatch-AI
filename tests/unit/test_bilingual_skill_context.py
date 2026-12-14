import pytest

from careermatch.skills import SkillExtractor, SkillWarning

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.fixture(scope="module")
def extractor():
    return SkillExtractor()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Machine learning engineer with professional experience in SQL.",
            [("Machine Learning", "positive"), ("SQL", "positive")],
        ),
        (
            "Python, Machine Learning, Deep Learning, PyTorch.",
            [
                ("Python", "positive"),
                ("Machine Learning", "positive"),
                ("Deep Learning", "positive"),
                ("PyTorch", "positive"),
            ],
        ),
        ("Built reinforcement learning systems in Python.", [("Python", "positive")]),
        ("I am learning about SQL.", [("SQL", "learning")]),
        ("Learning: SQL, Redis.", [("SQL", "learning"), ("Redis", "learning")]),
        ("I am learning new frameworks, including Angular.", [("Angular", "learning")]),
        (
            "Learning Python for data analysis.",
            [("Python", "learning"), ("Data Analysis", "positive")],
        ),
        ("Python (currently learning).", [("Python", "learning")]),
        (
            "Kubernetes öğreniyorum ve Docker kullanıyorum.",
            [("Kubernetes", "learning"), ("Docker", "positive")],
        ),
        ("Currently learning Python.", [("Python", "learning")]),
        ("Currently learning Machine Learning.", [("Machine Learning", "learning")]),
        ("Currently learning TensorFlow.", [("TensorFlow", "learning")]),
        (
            "Learning Deep Learning, Python and PyTorch.",
            [("Deep Learning", "learning"), ("Python", "learning"), ("PyTorch", "learning")],
        ),
        (
            "Experienced in Python and currently learning Redis.",
            [("Python", "positive"), ("Redis", "learning")],
        ),
        (
            "I am studying SQL and building services with Java.",
            [("SQL", "learning"), ("Java", "positive")],
        ),
        ("No experience with Kubernetes.", [("Kubernetes", "negated")]),
        ("Not familiar with TypeScript.", [("TypeScript", "negated")]),
        (
            "No experience with Python, Java or C++.",
            [("Python", "negated"), ("Java", "negated"), ("C++", "negated")],
        ),
        ("Pandas ile eksik kayıtları inceledim.", [("Pandas", "positive")]),
        ("Pandas ile eksik satırları temizledim.", [("Pandas", "positive")]),
        ("Pandas ile ilgili bir makale okudum.", [("Pandas", "ambiguous")]),
        ("Pandas", [("Pandas", "ambiguous")]),
        ("Grade C ile çalıştım.", [("C", "ambiguous")]),
        ("I used Pandas to fill missing values.", [("Pandas", "positive")]),
        ("Docker experience is missing.", [("Docker", "negated")]),
        ("Docker is missing from my skill set.", [("Docker", "negated")]),
        ("Python is missing a feature.", [("Python", "positive")]),
        ("Django ile eksik işlevleri geliştirdim.", [("Django", "positive")]),
        ("Pandas bilgim eksik.", [("Pandas", "negated")]),
        ("Pandas konusunda deneyimim yok.", [("Pandas", "negated")]),
        ("Makine öğrenmesi öğreniyorum.", [("Machine Learning", "learning")]),
        ("Makine öğrenmesi modelleri geliştirdim.", [("Machine Learning", "positive")]),
        ("NumPy ile eksik değerleri doldurdum.", [("NumPy", "positive")]),
        ("Java ile eksik özellikleri tamamladım.", [("Java", "positive")]),
        ("I used Python to locate missing records.", [("Python", "positive")]),
        ("I implemented missing functionality using JavaScript.", [("JavaScript", "positive")]),
        ("Pandas ile çalıştım ve SQL öğreniyorum.", [("Pandas", "positive"), ("SQL", "learning")]),
        ("Docker ve Kubernetes bilgim eksik.", [("Docker", "negated"), ("Kubernetes", "negated")]),
        (
            "İstanbul’da Python kullandım, Redis konusunda deneyimim yok.",
            [("Python", "positive"), ("Redis", "negated")],
        ),
        (
            "Python ve SQL öğreniyorum, Docker kullandım.",
            [("Python", "learning"), ("SQL", "learning"), ("Docker", "positive")],
        ),
        (
            "I used SQL, currently learning Redis; no experience with Docker.",
            [("SQL", "positive"), ("Redis", "learning"), ("Docker", "negated")],
        ),
        (
            "Skills: C, C++, C#, Java, JavaScript, Deep   Learning\nLearning SQL.",
            [
                ("C", "positive"),
                ("C++", "positive"),
                ("C#", "positive"),
                ("Java", "positive"),
                ("JavaScript", "positive"),
                ("Deep Learning", "positive"),
                ("SQL", "learning"),
            ],
        ),
        (
            "I react quickly to changes in Machine Learning.",
            [("React", "ambiguous"), ("Machine Learning", "positive")],
        ),
        (
            "Machine Learning and Deep Learning.\nMaybe Redis? No prior Git experience.",
            [
                ("Machine Learning", "positive"),
                ("Deep Learning", "positive"),
                ("Redis", "ambiguous"),
                ("Git", "negated"),
            ],
        ),
    ],
)
def test_predicate_targets_and_offsets(extractor, text, expected):
    result = extractor.extract(text)
    assert [(m.name, m.status.value) for m in result.mentions] == expected
    for m in result.mentions:
        assert text[m.evidence.start : m.evidence.end] == m.matched_expression


@pytest.mark.parametrize(
    "text",
    [
        "Technical Skills\nPandas, Machine Learning\nNo experience with Pandas.",
        "Teknik Beceriler\nPandas, Makine Öğrenmesi\nPandas bilgim eksik.",
    ],
)
def test_explicit_conflicts_still_override_list_entries(extractor, text):
    result = extractor.extract(text)
    assert result.detected_skills == ("Machine Learning",)
    assert SkillWarning.CONFLICTING_MENTIONS in result.warnings
    assert [m.status.value for m in result.mentions if m.name == "Pandas"] == [
        "positive",
        "negated",
    ]
