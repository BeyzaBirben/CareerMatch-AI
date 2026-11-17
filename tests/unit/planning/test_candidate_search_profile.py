import pytest
from pydantic import ValidationError

from careermatch.planning import (
    PlanningError,
    PlanningWarning,
    PlanStatus,
    RoleSource,
    SearchPreferences,
    approve_roles,
)
from careermatch.schemas import CandidateProfile


def test_profile_reduces_data_and_preserves_original(candidate, planner):
    original = {name: getattr(candidate, name) for name in CandidateProfile.model_fields}
    profile = planner.prepare(candidate)
    assert profile.profile_id == candidate.profile_id
    assert profile.years_experience is None
    assert profile.confirmed_skill_ids == ("python", "fastapi", "postgresql", "docker")
    assert "rest_api" in profile.detected_skill_ids
    assert profile.accepted_detected_skill_ids == ()
    assert profile.filters.city is profile.filters.country is None
    assert not hasattr(profile, "clean_text")
    assert not hasattr(profile, "education_summary")
    assert original == {name: getattr(candidate, name) for name in CandidateProfile.model_fields}
    serialized = profile.model_dump_json() + str(dict(profile)) + repr(profile)
    for private in [
        str(candidate.profile_id),
        "fictional@example.invalid",
        "Fictional University",
        "+90 555",
        candidate.clean_text,
    ]:
        assert private not in serialized


def test_aliases_are_normalized_without_auto_confirming(planner):
    candidate = CandidateProfile(
        source_file_type="pdf",
        clean_text="Synthetic",
        confirmed_skills=["JS", "node js"],
        detected_skills=["PYTHON", "Docker"],
    )
    profile = planner.prepare(candidate, SearchPreferences(accepted_detected_skills=["Docker"]))
    assert profile.confirmed_skill_ids == ("javascript", "nodejs")
    assert profile.detected_skill_ids == ("python", "docker")
    assert profile.accepted_detected_skill_ids == ("docker",)
    assert "python" not in profile.approved_skill_ids
    assert candidate.confirmed_skills == ("JS", "node js")


def test_explicit_accept_all_is_separate_from_confirmed(candidate, planner):
    profile = planner.prepare(candidate, SearchPreferences(use_detected_skills=True))
    assert profile.accepted_detected_skill_ids == profile.detected_skill_ids
    assert profile.confirmed_skill_ids == ("python", "fastapi", "postgresql", "docker")


def test_explicit_subset_overrides_accept_all(candidate, planner):
    profile = planner.prepare(
        candidate,
        SearchPreferences(
            use_detected_skills=True,
            accepted_detected_skills=["REST API"],
        ),
    )
    assert profile.accepted_detected_skill_ids == ("rest_api",)


def test_exclusions_and_manual_additions(candidate, planner):
    profile = planner.prepare(
        candidate,
        SearchPreferences(
            excluded_skills=["Docker"],
            additional_confirmed_skills=["JS"],
        ),
    )
    assert "docker" in profile.excluded_skill_ids
    assert "docker" not in (*profile.confirmed_skill_ids, *profile.detected_skill_ids)
    assert "javascript" in profile.confirmed_skill_ids
    assert all(
        "docker" not in suggestion.matched_supporting_skill_ids
        for suggestion in profile.suggested_roles
    )


@pytest.mark.parametrize(
    "preferences",
    [
        {"excluded_skills": ["Docker"], "additional_confirmed_skills": ["Docker"]},
        {"excluded_skills": ["Docker"], "accepted_detected_skills": ["Docker"]},
        {"accepted_detected_skills": ["Terraform"]},
        {"additional_confirmed_skills": ["Unknown Tool"]},
        {"excluded_skills": ["Unknown Tool"]},
        {"selected_roles": ["Backend Developer"], "rejected_roles": ["Backend Engineer"]},
    ],
)
def test_conflicting_or_unrecognized_actions_are_invalid(preferences, candidate, planner):
    assert (
        planner.plan(candidate, SearchPreferences(**preferences)).status
        == PlanStatus.INVALID_PREFERENCES
    )


def test_unknown_existing_values_are_omitted_with_safe_warnings(planner):
    candidate = CandidateProfile(
        source_file_type="pdf",
        clean_text="Synthetic",
        confirmed_skills=["PRIVATE_SENTINEL"],
        detected_skills=["UNKNOWN_SENTINEL"],
        target_roles=["UNRECOGNIZED_SENTINEL"],
    )
    profile = planner.prepare(candidate)
    assert profile.confirmed_skill_ids == profile.detected_skill_ids == ()
    assert PlanningWarning.UNKNOWN_CONFIRMED_SKILL in profile.warnings
    assert PlanningWarning.UNKNOWN_DETECTED_SKILL in profile.warnings
    assert PlanningWarning.UNKNOWN_PROFILE_ROLE in profile.warnings
    assert "SENTINEL" not in profile.model_dump_json()


def test_user_role_wins_over_profile_preference_and_skill_suggestions(candidate, planner):
    values = {name: getattr(candidate, name) for name in CandidateProfile.model_fields}
    values["target_roles"] = ["Backend Engineer"]
    candidate = CandidateProfile.model_validate(values)
    profile = planner.prepare(candidate, SearchPreferences(selected_roles=["Data Analyst"]))
    assert profile.profile_role_ids == ("backend_developer",)
    assert [(value.role_id, value.source) for value in profile.selected_roles] == [
        ("data_analyst", RoleSource.USER_SELECTION),
    ]
    assert candidate.target_roles == ("Backend Engineer",)
    assert PlanningWarning.SELECTED_ROLE_NOT_SUGGESTED in profile.warnings


def test_existing_profile_preference_is_an_explicit_source(candidate, planner):
    values = {name: getattr(candidate, name) for name in CandidateProfile.model_fields}
    values["target_roles"] = ["Backend Developer"]
    profile = planner.prepare(CandidateProfile.model_validate(values))
    assert profile.selected_roles[0].source == RoleSource.PROFILE_PREFERENCE


def test_rejecting_a_role_removes_it_without_automatic_replacement(candidate, planner):
    profile = planner.prepare(candidate, SearchPreferences(rejected_roles=["Backend Developer"]))
    assert "backend_developer" not in {value.role_id for value in profile.suggested_roles}
    assert profile.selected_roles == ()
    assert planner.build(profile).queries == ()


def test_suggestion_approval_is_an_explicit_immutable_transition(candidate, planner):
    profile = planner.prepare(candidate)
    assert profile.selected_roles == ()
    assert planner.build(profile).status == PlanStatus.NEEDS_ROLE_SELECTION
    approved = approve_roles(
        profile, ["Backend Engineer"], role_catalog=planner.role_catalog, taxonomy=planner.taxonomy
    )
    assert approved.selected_roles[0].source == RoleSource.APPROVED_SUGGESTION
    assert planner.build(approved).status == PlanStatus.READY
    assert profile.selected_roles == ()


def test_approval_rejects_non_suggested_roles(candidate, planner):
    with pytest.raises(PlanningError):
        approve_roles(planner.prepare(candidate), ["Data Scientist"])


def test_known_experience_never_infers_seniority(planner):
    candidate = CandidateProfile(
        source_file_type="pdf",
        clean_text="Synthetic",
        years_experience=15,
        target_roles=["Python Developer"],
    )
    profile = planner.prepare(candidate)
    assert profile.years_experience == 15
    assert profile.seniority is None
    assert planner.build(profile).queries[0].phrase == "Python Developer"


@pytest.mark.parametrize(
    "values",
    [
        {"use_detected_skills": 1},
        {"query_language": "de"},
        {"selected_roles": ["x" * 121]},
        {"additional_confirmed_skills": ["Python"] * 21},
    ],
)
def test_preferences_validation_redacts_inputs(values):
    with pytest.raises(ValidationError) as error:
        SearchPreferences(**values)
    assert "x" * 121 not in str(error.value) + str(error.value.errors())


def test_profile_is_frozen(search_profile):
    with pytest.raises(ValidationError):
        search_profile.confirmed_skill_ids = ()
