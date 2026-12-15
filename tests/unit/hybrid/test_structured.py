import pytest

from careermatch.matching.hybrid import HybridRankingConfig
from careermatch.matching.hybrid.evidence import prepare_evidence
from careermatch.matching.hybrid.scoring import match_experience, match_role, match_skills
from careermatch.planning import SearchPreferences
from careermatch.skills import enrich_candidate_skills


def evidence(ranker, person, **preferences):
    return prepare_evidence(
        person, SearchPreferences(**preferences), ranker.extractor, ranker.catalog
    )


@pytest.mark.parametrize(
    "text,fields,prefs,name,kind",
    [
        ("JS projects", {"confirmed_skills": ["JS"]}, {}, "JavaScript", "user_confirmed"),
        (
            "I used Postgres.",
            {"detected_skills": ["Postgres"]},
            {"accepted_detected_skills": ["Postgres"]},
            "PostgreSQL",
            "user_accepted",
        ),
        ("I used TypeScript.", {}, {}, "TypeScript", "detected_positive"),
        (
            "I used Docker.",
            {"confirmed_skills": ["Docker"]},
            {"excluded_skills": ["Docker"]},
            "Docker",
            "excluded",
        ),
        ("I never used Docker.", {}, {}, "Docker", "negated"),
        ("I am learning Docker.", {}, {}, "Docker", "learning"),
        ("Maybe Docker.", {}, {}, "Docker", "ambiguous"),
        ("I used Docker. I never used Docker.", {}, {}, "Docker", "ambiguous"),
        ("I never used Docker.", {"confirmed_skills": ["Docker"]}, {}, "Docker", "user_confirmed"),
    ],
)
def test_candidate_context(ranker, candidate, text, fields, prefs, name, kind):
    assert evidence(ranker, candidate(text, **fields), **prefs).skills[name] == kind


def test_reuse_positive_spans_and_recover_negative_context(ranker, candidate, monkeypatch):
    profile = enrich_candidate_skills(
        candidate("I used Docker and Python."), extractor=ranker.extractor
    )

    def unexpected(*args):
        pytest.fail("Unexpected repeat candidate extraction")

    monkeypatch.setattr(ranker.extractor, "extract", unexpected)
    assert evidence(ranker, profile).skills == {
        "Docker": "detected_positive",
        "Python": "detected_positive",
    }


@pytest.mark.parametrize(
    "held,required",
    [
        ("Java", "JavaScript"),
        ("React", "React Native"),
        ("Docker", "Kubernetes"),
        ("Git", "GitHub"),
        ("SQL", "PostgreSQL"),
        ("TensorFlow", "PyTorch"),
        ("C++", "C#"),
        ("C", "C++"),
    ],
)
def test_nearby_technologies_do_not_satisfy(ranker, job, candidate, held, required):
    person = evidence(ranker, candidate("Technical projects.", confirmed_skills=[held]))
    needs = ranker.interpreter.interpret(job(required_skills=[required]))
    skills = match_skills(person, needs, ranker.config)
    assert skills.score == 0 and skills.missing_required == (required,)


@pytest.mark.parametrize(
    "required,preferred,score,coverage",
    [
        (["Python"], [], 1, 0.8),
        ([], ["JS"], 1, 0.2),
        (["Python", "Java"], [], 0.5, 0.8),
        (["Java"], ["JS"], 0.2, 1),
        (["Python"], ["Java"], 0.8, 1),
        (["AuroraIR"], [], None, 0),
        ([], [], None, 0),
    ],
)
def test_category_coverage(ranker, job, candidate, required, preferred, score, coverage):
    person = evidence(ranker, candidate(confirmed_skills=["Python", "JavaScript"]))
    needs = ranker.interpreter.interpret(job(required_skills=required, preferred_skills=preferred))
    skills = match_skills(person, needs, ranker.config)
    if score is None:
        assert skills.score is None
    else:
        assert skills.score == pytest.approx(score)
    assert skills.category_coverage == coverage


def test_groups_count_once_and_partition_uncertainty(ranker, candidate, job):
    person = evidence(ranker, candidate("I used Python. Maybe Docker. Learning Java."))
    needs = ranker.interpreter.interpret(job("Requirements: Python or Java; Docker is required"))
    result = match_skills(person, needs, ranker.config)
    assert result.score == pytest.approx(0.375) and result.satisfied_alternatives == (
        "Python / Java",
    )
    assert result.missing_required == ("Docker",) and result.uncertain == ("Docker",)
    assert result.learning == ("Java",) and result.matched_required == ("Python",)


@pytest.mark.parametrize(
    "years,required,score",
    [(2, 2, 1), (5, 2, 1), (1, 4, 0.25), (0, 0, 1), (None, 0, None), (0, None, None)],
)
def test_known_experience(ranker, job, years, required, score):
    req = ranker.interpreter.interpret(job(years_required=required))
    assert match_experience(years, req)[0] == score


@pytest.mark.parametrize(
    "title,selected,expected",
    [
        ("Backend Geliştirici", ["backend_developer"], 1),
        ("Backend Engineer", ["frontend_developer", "backend_developer"], 1),
        ("Java Developer", ["backend_developer"], 0.5),
        ("Data Analyst", ["frontend_developer"], 0),
        ("Backend Developer", [], None),
    ],
)
def test_catalog_roles(ranker, title, selected, expected):
    assert (
        match_role(tuple(selected), ranker.catalog.resolve(title).id, ranker.catalog, 0.5)[0]
        == expected
    )


def test_no_implicit_or_unknown_role(ranker, candidate):
    person = evidence(ranker, candidate(confirmed_skills=["Python", "FastAPI", "SQL"]))
    assert not person.roles
    assert match_role(
        ("backend_developer",), None, ranker.catalog, HybridRankingConfig().related
    ) == (None, "ROLE_UNKNOWN")
