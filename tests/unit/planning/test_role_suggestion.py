import pytest

from careermatch.planning import PlanningError, suggest_roles


@pytest.mark.parametrize(
    ("skills", "expected"),
    [
        (["Python", "FastAPI", "PostgreSQL", "Docker", "REST API"], "backend_developer"),
        (["React", "JS", "Git"], "frontend_developer"),
        (["Python", "Machine Learning", "Pandas", "NumPy"], "data_scientist"),
        (["Python", "PyTorch", "Machine Learning"], "machine_learning_engineer"),
        (["Android", "Kotlin"], "android_developer"),
        (["SQL", "PostgreSQL"], "database_developer"),
    ],
)
def test_role_families_have_explicit_core_evidence(skills, expected, planner):
    suggestions = suggest_roles(
        skills, planner.role_catalog, taxonomy=planner.taxonomy, max_suggestions=5
    )
    suggestion = next(value for value in suggestions if value.role_id == expected)
    role = planner.role_catalog.by_id(expected)
    assert len(suggestion.core_evidence) == len(role.core_groups)
    assert all(evidence.skill_ids for evidence in suggestion.core_evidence)
    assert suggestion.status == "suggested"
    assert suggestion.score_interpretation == "rule_based_skill_overlap"
    assert "SKILL_OVERLAP_NOT_QUALIFICATION" in suggestion.reason_codes
    assert 0.8 <= suggestion.rule_score <= 1.0


@pytest.mark.parametrize("skills", [[], ["Docker"], ["PostgreSQL"], ["Git", "Docker"]])
def test_supporting_skills_alone_do_not_establish_a_role(skills, planner):
    assert suggest_roles(skills, planner.role_catalog, taxonomy=planner.taxonomy) == ()


def test_alternative_core_technologies_are_not_all_required(planner):
    suggestions = suggest_roles(
        ["Java", "Spring Boot"], planner.role_catalog, taxonomy=planner.taxonomy, max_suggestions=5
    )
    assert "backend_developer" in {value.role_id for value in suggestions}


def test_more_core_alternatives_do_not_inflate_the_score(planner):
    first = suggest_roles(
        ["Python", "FastAPI"], planner.role_catalog, taxonomy=planner.taxonomy, max_suggestions=5
    )
    second = suggest_roles(
        ["Python", "Java", "FastAPI", "Django"],
        planner.role_catalog,
        taxonomy=planner.taxonomy,
        max_suggestions=5,
    )
    left = next(value for value in first if value.role_id == "backend_developer")
    right = next(value for value in second if value.role_id == "backend_developer")
    assert left.rule_score == right.rule_score


def test_deterministic_order_and_bounds_without_seniority(planner):
    skills = ["Python", "FastAPI", "Docker", "PostgreSQL", "REST API"]
    first = suggest_roles(skills, planner.role_catalog, taxonomy=planner.taxonomy)
    second = suggest_roles(list(reversed(skills)), planner.role_catalog, taxonomy=planner.taxonomy)
    assert first == second
    assert len(first) <= 3
    assert len({value.role_id for value in first}) == len(first)
    assert all("Senior" not in value.title and "Lead" not in value.title for value in first)


@pytest.mark.parametrize("maximum", [0, 6, True, 2.5])
def test_suggestion_limit_is_strict(maximum, planner):
    with pytest.raises(PlanningError):
        suggest_roles(["Python"], planner.role_catalog, max_suggestions=maximum)


def test_unknown_skill_cannot_become_evidence(planner):
    with pytest.raises(PlanningError) as error:
        suggest_roles(["private@example.invalid"], planner.role_catalog)
    assert "private@" not in str(error.value)
