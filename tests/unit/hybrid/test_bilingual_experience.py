import pytest

from careermatch.matching.hybrid.requirements import RequirementInterpreter
from careermatch.matching.hybrid.scoring import match_experience
from careermatch.skills import SkillExtractor


@pytest.fixture(scope="module")
def interpreter():
    return RequirementInterpreter(SkillExtractor())


@pytest.mark.parametrize(
    ("description", "minimum", "maximum", "unit", "kind"),
    [
        ("At least 3 years of experience.", 3, None, "years", "mandatory"),
        ("Minimum 3 years of professional experience.", 3, None, "years", "mandatory"),
        ("3+ years of software development experience.", 3, None, "years", "mandatory"),
        ("2–4 years of relevant experience.", 2, 4, "years", "mandatory"),
        ("Between two and four years of experience.", 2, 4, "years", "mandatory"),
        ("A minimum of three years in backend development.", 3, None, "years", "mandatory"),
        ("One year of professional experience.", 1, None, "years", "mandatory"),
        ("Six months of relevant experience.", 0.5, None, "months", "mandatory"),
        ("No prior experience required.", 0, None, None, "not_required"),
        ("Ideally two years of experience.", 2, None, "years", "preferred"),
        ("Three years of experience preferred.", 3, None, "years", "preferred"),
        ("En az 3 yıl deneyim.", 3, None, "years", "mandatory"),
        ("Minimum 3 yıl yazılım geliştirme deneyimi.", 3, None, "years", "mandatory"),
        ("3 yıl ve üzeri deneyim.", 3, None, "years", "mandatory"),
        ("2–4 yıl deneyim.", 2, 4, "years", "mandatory"),
        ("En az iki yıl deneyim.", 2, None, "years", "mandatory"),
        ("Altı ay deneyim.", 0.5, None, "months", "mandatory"),
        ("Tercihen 2 yıl deneyim.", 2, None, "years", "preferred"),
        ("Deneyim şartı aranmaz.", 0, None, None, "not_required"),
        ("Deneyim gerekmemektedir.", 0, None, None, "not_required"),
        ("2+ years of experience preferred but not required.", 2, None, "years", "preferred"),
        ("General experience: 0 years.", 0, None, "years", "mandatory"),
    ],
)
def test_general_and_preferred_evidence(
    job, interpreter, description, minimum, maximum, unit, kind
):
    result = interpreter.interpret(job(description))
    assert result.minimum_years == (None if kind == "preferred" else minimum)
    assert len(result.experience) == 1
    item = result.experience[0]
    assert (item.scope, item.kind, item.minimum_years, item.maximum_years, item.unit) == (
        "general",
        kind,
        minimum,
        maximum,
        unit,
    )
    assert item.skills == ()
    assert item.source == "description"


@pytest.mark.parametrize(
    ("description", "minimum", "skills"),
    [
        ("Three years of Python experience.", 3, ("Python",)),
        ("Two years working with React.", 2, ("React",)),
        ("Three years of experience with either Java or Kotlin.", 3, ("Java", "Kotlin")),
        ("Python ile en az 2 yıl deneyim.", 2, ("Python",)),
        ("Experience with Kubernetes: at least six months.", 0.5, ("Kubernetes",)),
    ],
)
def test_specific_experience_separate_from_professional_tenure(
    job, interpreter, description, minimum, skills
):
    result = interpreter.interpret(job(description))
    assert (result.minimum_years, result.experience_scope) == (None, "specific")
    assert [
        (item.scope, item.kind, item.minimum_years, item.skills) for item in result.experience
    ] == [("specific", "mandatory", minimum, skills)]
    assert match_experience(20, result)[0] is None


@pytest.mark.parametrize(
    "description",
    [
        "Five years of software development, including two years of AWS.",
        "Yazılım geliştirmede 5 yıl, AWS konusunda 2 yıl deneyim.",
    ],
)
def test_independent_general_and_specific_tenure(job, interpreter, description):
    result = interpreter.interpret(job(description))
    assert (result.minimum_years, result.experience_scope) == (5, "general")
    assert [(item.scope, item.minimum_years, item.skills) for item in result.experience] == [
        ("general", 5, ()),
        ("specific", 2, ("AWS",)),
    ]


@pytest.mark.parametrize(
    "description",
    [
        "Founded in 2020. A team of 10 engineers. 24/7 service availability.",
        "30 days of annual leave. 12-month employment contract. 40 hours per week.",
        "Training provided for six months. Salary of 100,000 per year.",
        "Our infrastructure runs version 3 of a software package.",
        "2020 yılında kurulmuştur. 10 kişilik ekip. 12 aylık sözleşme.",
        "Haftalık 40 saat. 6 aylık eğitim programı.",
        "Our team has six years of experience with Python.",
        "Senior Backend Engineer.",
    ],
)
def test_nonqualification_numbers_leave_no_experience_evidence(job, interpreter, description):
    result = interpreter.interpret(job(description))
    assert result.minimum_years is None
    assert result.experience == ()


def test_multiple_statements_do_not_silently_resolve_conflicts(job, interpreter):
    result = interpreter.interpret(
        job("At least 3 years of experience. Minimum five years of experience.")
    )
    assert result.minimum_years is None
    assert result.experience_scope == "uncertain"
    assert [item.minimum_years for item in result.experience] == [3, 5]
    assert "CONTRADICTORY_EXPERIENCE" in result.warnings


def test_optional_and_mandatory_experience_both_survive(job, interpreter):
    result = interpreter.interpret(
        job("At least 3 years of experience. Ideally five years of experience.")
    )
    assert result.minimum_years == 3
    assert [(item.kind, item.minimum_years) for item in result.experience] == [
        ("mandatory", 3),
        ("preferred", 5),
    ]
    assert match_experience(2, result)[0] == pytest.approx(2 / 3)
    assert match_experience(None, result)[0] is None


def test_zero_and_unknown_candidate_remain_distinct(job, interpreter):
    result = interpreter.interpret(job("No prior experience required."))
    assert match_experience(0, result)[0] == 1
    assert match_experience(None, result)[0] is None


def test_no_requirement_and_explicit_experience_are_conflicting(job, interpreter):
    result = interpreter.interpret(
        job("No prior experience required. At least 3 years of experience.")
    )
    assert result.minimum_years is None
    assert result.experience_scope == "uncertain"
    assert "CONTRADICTORY_EXPERIENCE" in result.warnings


@pytest.mark.parametrize(
    "description",
    [
        "Between four and two years of experience.",
        "Three years of professional experience or an equivalent certification.",
    ],
)
def test_unsupported_experience_is_preserved_but_unassessable(job, interpreter, description):
    result = interpreter.interpret(job(description))
    assert result.minimum_years is None
    assert result.experience_scope == "uncertain"
    assert [item.kind for item in result.experience] == ["uncertain"]


@pytest.mark.parametrize(
    "description",
    [
        "Must have three years of professional experience and Terraform is preferred.",
        "Python, at least three years of experience.",
        "A minimum of three years of experience, Python preferred.",
    ],
)
def test_independent_technical_mentions_do_not_change_general_minimum(
    job, interpreter, description
):
    result = interpreter.interpret(job(description))
    assert (result.minimum_years, result.experience_scope) == (3, "general")
    assert len(result.experience) == 1 and result.experience[0].kind == "mandatory"


def test_capital_turkish_preference_heading_does_not_become_mandatory(job, interpreter):
    result = interpreter.interpret(job("TERCİH EDİLEN NİTELİKLER:\n- En az 2 yıl deneyim."))
    assert result.minimum_years is None
    assert [(sample.kind, sample.minimum_years) for sample in result.experience] == [
        ("preferred", 2)
    ]


def test_explicit_employment_domain_qualifier_does_not_hide_technology_tenure(job, interpreter):
    result = interpreter.interpret(job("Three years of software development experience using AWS."))
    assert result.minimum_years is None
    assert [
        (sample.scope, sample.skills, sample.minimum_years) for sample in result.experience
    ] == [("specific", ("AWS",), 3)]


def test_maximum_bound_stays_separate_from_minimum(job, interpreter):
    result = interpreter.interpret(job("Up to three years of professional experience."))
    assert result.minimum_years is None
    assert [
        (sample.kind, sample.minimum_years, sample.maximum_years) for sample in result.experience
    ] == [("uncertain", None, 3)]


@pytest.mark.parametrize(
    "description",
    [
        "Python experience is not required.",
        "No prior Python experience required.",
        "Python konusunda deneyim şartı aranmaz.",
    ],
)
def test_absent_skill_tenure_is_not_absent_career_experience(job, interpreter, description):
    result = interpreter.interpret(job(description))
    assert result.minimum_years is None
    assert all(sample.scope == "specific" for sample in result.experience)


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("EN AZ İKİ YIL DENEYİM.", 2),
        ("ALTI AY DENEYİM.", 0.5),
    ],
)
def test_uppercase_turkish_numbers_use_unicode_case_rules(job, interpreter, description, expected):
    assert interpreter.interpret(job(description)).minimum_years == expected


@pytest.mark.parametrize(
    "description",
    [
        "We hire at all levels. Our team includes new graduates and engineers with 20 years "
        "of experience.",
        "We hire at all levels, from new graduates to product leaders with 20 years of "
        "experience.",
        "We hire at all levels and our team includes both new graduates and product leaders "
        "with 20 years of experience.",
        "You will join a team that includes new graduates and product leaders with 20 years "
        "of experience.",
        "Work alongside product leaders with 20 years of experience.",
        "Our founders have 15 years of industry experience.",
        "Our engineering team has a combined 40 years of experience.",
        "We have been building software for 10 years.",
        "Our clients have 10+ years of domain experience.",
        "Our current employees average 8 years of experience.",
        "With 12 years of experience in the market, our company serves global teams.",
        "Founded by veterans with 20 years of experience.",
        "Ekibimizde 20 yıllık deneyime sahip mühendisler bulunmaktadır.",
        "Ekibimizde 20 yıl deneyimli mühendisler bulunmaktadır.",
        "Kurucularımızın 15 yıllık sektör deneyimi vardır.",
        "Şirketimiz 10 yıldır yazılım geliştirmektedir.",
        "Müşterilerimiz 15 yıllık sektör deneyimine sahiptir.",
    ],
)
def test_non_candidate_team_founder_company_experience_ignored(job, interpreter, description):
    result = interpreter.interpret(job(description, title="Product Engineer (all levels)"))
    assert result.minimum_years is None
    assert result.experience == ()
    assert result.experience_scope == "uncertain"
    for years in (1.0, 2.0, 3.0):
        assert match_experience(years, result)[0] is None


@pytest.mark.parametrize(
    ("description", "expected_years"),
    [
        ("Candidates must have at least three years of experience.", 3.0),
        ("You should have five years of professional experience.", 5.0),
        ("At least two years of experience working in an engineering team.", 2.0),
        ("We are looking for a developer with three years of experience.", 3.0),
        ("We are seeking an engineer with at least 4 years of experience.", 4.0),
        ("En az üç yıl yazılım geliştirme deneyimi olan adaylar.", 3.0),
        ("Adayların iki yıl ekip çalışması deneyimine sahip olması gerekir.", 2.0),
    ],
)
def test_genuine_candidate_experience_including_team_context_preserved(
    job, interpreter, description, expected_years
):
    result = interpreter.interpret(job(description))
    assert (result.minimum_years, result.experience_scope) == (expected_years, "general")
    assert len(result.experience) == 1
    assert result.experience[0].kind == "mandatory"


@pytest.mark.parametrize(
    ("description", "expected_min", "expected_kind"),
    [
        (
            "Our founders have 20 years of experience. Applicants must have at least two years "
            "of software development experience.",
            2.0,
            "mandatory",
        ),
        (
            "Our team includes experienced engineers, but no prior experience is required from "
            "applicants.",
            0.0,
            "not_required",
        ),
        (
            "Ekibimizde 15 yıllık deneyime sahip mühendisler vardır. Adaylardan en az iki yıl "
            "deneyim beklenmektedir.",
            2.0,
            "mandatory",
        ),
    ],
)
def test_mixed_company_and_candidate_experience_statements(
    job, interpreter, description, expected_min, expected_kind
):
    result = interpreter.interpret(job(description))
    assert (result.minimum_years, result.experience_scope) == (expected_min, "general")
    assert "CONTRADICTORY_EXPERIENCE" not in result.warnings
    assert len(result.experience) == 1
    assert result.experience[0].kind == expected_kind
    if expected_min == 0.0:
        assert match_experience(0.0, result)[0] == 1.0
        assert match_experience(None, result)[0] is None
