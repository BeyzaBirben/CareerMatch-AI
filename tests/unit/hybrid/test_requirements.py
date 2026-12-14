import pytest

from careermatch.matching.hybrid.requirements import RequirementInterpreter
from careermatch.skills import SkillExtractor


@pytest.fixture(scope="module")
def interpreter():
    return RequirementInterpreter(SkillExtractor())


@pytest.mark.parametrize(
    "heading,kind",
    [
        ("Requirements", "required"),
        ("Required Skills", "required"),
        ("Must Have", "required"),
        ("Minimum Qualifications", "required"),
        ("Gereksinimler", "required"),
        ("Aranan Nitelikler", "required"),
        ("Zorunlu Beceriler", "required"),
        ("Gerekli Yetkinlikler", "required"),
        ("Preferred Qualifications", "preferred"),
        ("Nice to Have", "preferred"),
        ("Desirable Skills", "preferred"),
        ("Tercih Sebebi", "preferred"),
        ("Tercihen", "preferred"),
        ("Ek Nitelikler", "preferred"),
    ],
)
def test_bilingual_sections(job, interpreter, heading, kind):
    posting = job(heading + ":\n- JS\n- Postgres")
    profile = interpreter.interpret(posting)
    assert [(u.category, u.skills) for u in profile.units] == [
        (kind, ("JavaScript",)),
        (kind, ("PostgreSQL",)),
    ]
    for unit, word in zip(profile.units, ["JS", "Postgres"], strict=True):
        start, end = unit.locations[0]
        assert posting.description[start:end] == word


@pytest.mark.parametrize(
    "description,expected",
    [
        (
            "Our company uses Kubernetes, but this role requires Python and FastAPI.",
            [
                ("unclassified", ("Kubernetes",)),
                ("required", ("Python",)),
                ("required", ("FastAPI",)),
            ],
        ),
        ("No prior Docker experience required", [("not_required", ("Docker",))]),
        ("Kubernetes is not required", [("not_required", ("Kubernetes",))]),
        ("Requirements: Python or Java", [("required", ("Python", "Java"))]),
        ("Experience with either React or Angular", [("required", ("React", "Angular"))]),
        ("Zorunlu Beceriler: React veya Angular", [("required", ("React", "Angular"))]),
        ("Required Skills: Python or WarpSomething", [("uncertain", ("Python",))]),
        ("We operate Docker.", [("unclassified", ("Docker",))]),
    ],
)
def test_context(job, interpreter, description, expected):
    assert [
        (u.category, u.skills) for u in interpreter.interpret(job(description)).units
    ] == expected


def test_sentence_terminators_preserve_list_section_but_split_inline_context(job, interpreter):
    profile = interpreter.interpret(
        job(
            "Requirements\n- Python. Docker is helpful.\n"
            "Required Skills\n- C++.\n- SQL.\n"
            "Preferred Qualifications\n- Kubernetes.\n- Terraform."
        )
    )
    assert [(u.category, u.skills) for u in profile.units] == [
        ("required", ("Python",)),
        ("unclassified", ("Docker",)),
        ("required", ("C++",)),
        ("required", ("SQL",)),
        ("preferred", ("Kubernetes",)),
        ("preferred", ("Terraform",)),
    ]


def test_structured_authority_conflict_and_unknown(job, interpreter):
    profile = interpreter.interpret(
        job(
            "Python is not required. Required Skills: Docker",
            required_skills=["Python", "JS", "JavaScript", "AuroraIR"],
        )
    )
    required = [u.skills for u in profile.units if u.category == "required"]
    assert required == [("Python",), ("JavaScript",)]
    assert profile.unknown == ("AuroraIR",)
    assert "CONTRADICTORY_REQUIREMENTS" in profile.warnings
    assert all(not u.locations for u in profile.units if u.source == "structured")


def test_missing_snippet_and_conflicts(job, interpreter):
    assert interpreter.interpret(job()).units == ()
    p = interpreter.interpret(job("Python", description_quality="snippet"))
    assert p.units[0].category == "unclassified"
    p = interpreter.interpret(job("Requirements: Docker. Docker is not required."))
    assert all(u.category == "uncertain" for u in p.units)
    assert p.warnings == ("CONTRADICTORY_REQUIREMENTS",)


@pytest.mark.parametrize(
    "text,years,minimum,scope",
    [
        ("At least 3 years of experience", None, 3, "general"),
        ("En az 2 yıl mesleki deneyim", None, 2, "general"),
        ("At least 3 years of experience with Python", 3, 3, "specific"),
        ("Requires 5 years of Python experience", None, None, "specific"),
        ("At least 5 years of experience", 2, 2, "uncertain"),
        ("Founded 5 years ago", None, None, "uncertain"),
    ],
)
def test_experience_interpretation(job, interpreter, text, years, minimum, scope):
    result = interpreter.interpret(job(text, years_required=years))
    assert (result.minimum_years, result.experience_scope) == (minimum, scope)


def test_bounded_structured_fields_and_unknown_text_label(job, interpreter):
    with pytest.raises(ValueError, match="resource limit"):
        interpreter.interpret(job(required_skills=[str(i) for i in range(257)]))
    profile = interpreter.interpret(job("Required Skills: Python, AuroraIR"))
    assert profile.unknown == ("AuroraIR",)
    assert "UNKNOWN_JOB_SKILL" in profile.warnings


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        (
            "Required Skills: Python, Machine Learning and Deep Learning",
            [
                ("required", "Python"),
                ("required", "Machine Learning"),
                ("required", "Deep Learning"),
            ],
        ),
        (
            "Preferred Qualifications: Git and Machine Learning",
            [("preferred", "Git"), ("preferred", "Machine Learning")],
        ),
        ("Requirements: Kubernetes is not required.", [("not_required", "Kubernetes")]),
        ("Requirements: Currently learning Python.", [("uncertain", "Python")]),
        ("Gereksinimler: Pandas bilgim eksik.", [("uncertain", "Pandas")]),
    ],
)
def test_skill_context_preserves_requirement_scope(job, interpreter, description, expected):
    units = interpreter.interpret(job(description)).units
    assert [(unit.category, unit.skills) for unit in units] == [
        (category, (name,)) for category, name in expected
    ]
