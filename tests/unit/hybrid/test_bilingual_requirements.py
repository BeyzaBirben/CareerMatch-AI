import pytest

from careermatch.matching.hybrid.requirements import RequirementInterpreter
from careermatch.providers.normalization import sanitize
from careermatch.skills import SkillExtractor


@pytest.fixture(scope="module")
def interpreter():
    return RequirementInterpreter(SkillExtractor())


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Required qualifications\n- Python and SQL\n- React, Angular or Vue.js\n"
            "Bonus points\n- Docker\nResponsibilities\n- Work with Kubernetes.",
            [
                ("required", ("Python",)),
                ("required", ("SQL",)),
                ("required", ("React", "Angular", "Vue.js")),
                ("preferred", ("Docker",)),
                ("unclassified", ("Kubernetes",)),
            ],
        ),
        (
            "Teknik gereksinimler\n- Python ve SQL\n"
            "- Şu teknolojilerden en az biri: React, Angular veya Vue.js\n"
            "Artı özellikler\n- Docker\nKullandığımız teknolojiler\n- Kubernetes.",
            [
                ("required", ("Python",)),
                ("required", ("SQL",)),
                ("required", ("React", "Angular", "Vue.js")),
                ("preferred", ("Docker",)),
                ("unclassified", ("Kubernetes",)),
            ],
        ),
        ("Proficiency in FastAPI or Django is essential.", [("required", ("FastAPI", "Django"))]),
        (
            "At least one of Python, Java or Go is required.",
            [("required", ("Python", "Java", "Go"))],
        ),
        ("Must have experience with AWS or Azure.", [("required", ("AWS", "Microsoft Azure"))]),
        (
            "Qualifications\n- Familiarity with SQL\n- Docker is optional.",
            [("uncertain", ("SQL",)), ("not_required", ("Docker",))],
        ),
        ("Must know either PostgreSQL or MySQL.", [("required", ("PostgreSQL", "MySQL"))]),
        ("AWS veya Azure deneyimi zorunludur.", [("required", ("AWS", "Microsoft Azure"))]),
        ("Olmazsa olmazlar\n- FastAPI ya da Django", [("required", ("FastAPI", "Django"))]),
        ("Docker experience is preferred but not required.", [("preferred", ("Docker",))]),
        ("Kubernetes deneyim şartı aranmaz.", [("not_required", ("Kubernetes",))]),
        (
            "Our technology stack\n- Docker is required for this service.",
            [("unclassified", ("Docker",))],
        ),
        ("Python required?", [("uncertain", ("Python",))]),
        ("We will teach you Kubernetes.", [("learning", ("Kubernetes",))]),
        (
            "Python and SQL are required; Docker or Kubernetes is preferred.",
            [
                ("required", ("Python",)),
                ("required", ("SQL",)),
                ("preferred", ("Docker", "Kubernetes")),
            ],
        ),
        (
            "Requirements: Python or Java and Docker",
            [("uncertain", ("Python",)), ("uncertain", ("Java",)), ("uncertain", ("Docker",))],
        ),
        (
            "Requirements: Python and (Java or Go).",
            [("uncertain", ("Python",)), ("uncertain", ("Java",)), ("uncertain", ("Go",))],
        ),
        (
            "Required skills: Python, Java or an equivalent language.",
            [("uncertain", ("Python",)), ("uncertain", ("Java",))],
        ),
        (
            "Requirements\n- FastAPI\n- Terraform is a plus.",
            [("required", ("FastAPI",)), ("preferred", ("Terraform",))],
        ),
        (
            "Zorunlu nitelikler\n- SQL\n- Terraform artı avantaj sağlar.",
            [("required", ("SQL",)), ("preferred", ("Terraform",))],
        ),
        ("Requirements\n- React quickly to emergencies.", [("uncertain", ("React",))]),
        (
            "Zorunlu nitelikler\n- Makine öğrenmesi ve Derin Öğrenme\n"
            "İş tanımı\n- Pandas ile eksik kayıtları inceleme.",
            [
                ("required", ("Machine Learning",)),
                ("required", ("Deep Learning",)),
                ("unclassified", ("Pandas",)),
            ],
        ),
        (
            "We use C, C++, C#, Java and JavaScript.",
            [
                ("unclassified", ("C",)),
                ("unclassified", ("C++",)),
                ("unclassified", ("C#",)),
                ("unclassified", ("Java",)),
                ("unclassified", ("JavaScript",)),
            ],
        ),
    ],
)
def test_bilingual_requirement_groups(job, interpreter, text, expected):
    parsed = interpreter.interpret(job(text))
    assert [(u.category, u.skills) for u in parsed.units] == expected
    for unit in parsed.units:
        assert unit.locations
        assert all(0 <= start < end <= len(text) for start, end in unit.locations)


def test_html_sections_keep_offsets(job, interpreter):
    html = (
        "<h2>Genel nitelikler</h2><ul><li>Python ve <strong>SQL</strong></li></ul>"
        "<h3>Tercih edilen nitelikler</h3><ul><li>Docker veya Kubernetes</li></ul>"
        "<script>Terraform</script><p>Yan haklar</p><p>Azure eğitimi</p>"
    )
    text, truncated = sanitize(html)
    assert not truncated and "Terraform" not in text
    units = interpreter.interpret(job(text)).units
    assert [(u.category, u.skills) for u in units] == [
        ("uncertain", ("Python",)),
        ("uncertain", ("SQL",)),
        ("preferred", ("Docker", "Kubernetes")),
        ("unclassified", ("Microsoft Azure",)),
    ]
    assert [text[start:end] for u in units for start, end in u.locations] == [
        "Python",
        "SQL",
        "Docker",
        "Kubernetes",
        "Azure",
    ]


def test_conflicting_required_and_preferred_becomes_uncertain(job, interpreter):
    parsed = interpreter.interpret(
        job("Required qualifications:\n- Python\nBonus points:\n- Python")
    )
    assert [(u.category, u.skills) for u in parsed.units] == [("uncertain", ("Python",))]
    assert "CONTRADICTORY_REQUIREMENTS" in parsed.warnings

