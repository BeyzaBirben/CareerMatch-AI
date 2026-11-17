import pytest

from careermatch.planning import (
    PlanningError,
    PlanningWarning,
    PlanStatus,
    RoleSource,
    SearchPreferences,
    build_search_plan,
)
from careermatch.schemas import SearchFilters


def test_explicit_location_remote_employment_and_limits_preserved(candidate, planner):
    filters = SearchFilters(
        city="İstanbul",
        country="Türkiye",
        remote_only=True,
        employment_types=["full_time"],
        max_results=17,
        max_age_days=14,
        providers=["jooble", "greenhouse", "lever"],
    )
    plan = planner.plan(
        candidate, SearchPreferences(selected_roles=["Backend Developer"]), filters=filters
    )
    assert plan.status == PlanStatus.READY
    assert plan.filters.city == "İstanbul"
    assert plan.filters.country == "Türkiye"
    assert plan.filters.work_modes == ("remote",)
    assert plan.filters.remote_only is True
    assert plan.filters.employment_types == ("full_time",)
    assert plan.filters.max_results == 17
    assert plan.filters.max_age_days == 14
    assert plan.filters.providers == ("jooble", "greenhouse", "lever")
    assert PlanningWarning.PROVIDER_CAPABILITIES_UNVERIFIED in plan.warnings


@pytest.mark.parametrize(
    ("work_modes", "employment_types"),
    [
        (["hybrid"], ["internship"]),
        (["onsite"], ["contract"]),
        (["remote", "hybrid"], ["full_time", "part_time"]),
    ],
)
def test_work_and_employment_preferences_are_preserved(
    work_modes, employment_types, candidate, planner
):
    filters = SearchFilters(work_modes=work_modes, employment_types=employment_types)
    profile = planner.prepare(candidate, SearchPreferences(filters=filters))
    assert profile.filters.work_modes == tuple(work_modes)
    assert profile.filters.employment_types == tuple(employment_types)


@pytest.mark.parametrize(
    "values",
    [
        {"remote_only": True, "work_modes": ["onsite"]},
        {"remote_only": True, "work_modes": ["remote", "hybrid"]},
        {"max_results": 0},
        {"max_results": 101},
        {"max_results": True},
        {"max_age_days": -1},
        {"max_age_days": 0},
        {"max_age_days": 2.5},
    ],
)
def test_filter_contract_rejects_conflicting_and_invalid_values(values, candidate, planner):
    plan = planner.plan(candidate, {"filters": values})
    assert plan.status == PlanStatus.INVALID_PREFERENCES
    assert plan.queries == ()


def test_missing_filters_do_not_imply_geography(candidate, planner):
    profile = planner.prepare(candidate)
    assert profile.filters.city is profile.filters.country is None
    assert profile.filters.work_modes is profile.filters.employment_types is None
    assert profile.filters.providers is None
    assert profile.filters.remote_only is False


def test_disagreeing_filter_sources_are_invalid(candidate, planner):
    preferences = SearchPreferences(filters=SearchFilters(country="Türkiye"))
    assert planner.plan(
        candidate, preferences, filters=SearchFilters(country="Germany")
    ).status == (PlanStatus.INVALID_PREFERENCES)


def test_builder_cannot_bypass_preference_validation(search_profile, planner):
    with pytest.raises(PlanningError):
        build_search_plan(
            search_profile,
            filters=SearchFilters(keywords=["PRIVATE_SENTINEL"]),
            role_catalog=planner.role_catalog,
            taxonomy=planner.taxonomy,
        )


def test_unapproved_free_text_keywords_are_dropped(candidate, planner):
    filters = SearchFilters(keywords=["PRIVATE_SENTINEL", "0555 000 0000", "Python"])
    plan = planner.plan(
        candidate, SearchPreferences(selected_roles=["Backend Developer"]), filters=filters
    )
    assert plan.filters.keywords is None
    assert PlanningWarning.KEYWORDS_REQUIRE_APPROVAL in plan.warnings
    assert "PRIVATE_SENTINEL" not in plan.model_dump_json()
    assert "0555" not in plan.model_dump_json()


def test_approved_keywords_require_controlled_skill_or_role(candidate, planner):
    preferences = SearchPreferences(
        approve_keywords=True,
        filters=SearchFilters(
            keywords=["JS", "Backend Engineer"],
        ),
    )
    profile = planner.prepare(candidate, preferences)
    assert profile.keyword_skill_ids == ("javascript",)
    assert profile.filters.keywords == ("JavaScript",)
    assert profile.selected_roles[0].role_id == "backend_developer"
    assert profile.selected_roles[0].source == RoleSource.APPROVED_KEYWORD


@pytest.mark.parametrize(
    "keyword",
    [
        "PRIVATE_SENTINEL",
        "0555 000 0000",
        "Python is my favorite language",
        "Fictional University",
    ],
)
def test_keyword_approval_does_not_authorize_arbitrary_sentences(keyword, candidate, planner):
    plan = planner.plan(
        candidate,
        SearchPreferences(
            approve_keywords=True,
            filters=SearchFilters(keywords=[keyword]),
        ),
    )
    assert plan.status == PlanStatus.INVALID_PREFERENCES
    assert keyword not in plan.model_dump_json()


@pytest.mark.parametrize(
    "location",
    [
        "123 Synthetic Street",
        "Fictional Mahallesi",
        "phone number",
        "A" * 61,
        "private@example.invalid",
        "https://example.invalid",
        "05550000000",
    ],
)
def test_contact_like_location_is_rejected_safely(location, candidate, planner):
    plan = planner.plan(candidate, {"filters": {"city": location}})
    assert plan.status == PlanStatus.INVALID_PREFERENCES
    assert location not in plan.model_dump_json()


def test_profile_uuid_cannot_be_used_as_provider(candidate, planner):
    plan = planner.plan(candidate, {"filters": {"providers": [str(candidate.profile_id)]}})
    assert plan.status == PlanStatus.INVALID_PREFERENCES
    assert str(candidate.profile_id) not in plan.model_dump_json()


def test_filter_roles_are_explicit_and_canonicalized(candidate, planner):
    profile = planner.prepare(candidate, filters=SearchFilters(target_roles=["Backend Engineer"]))
    assert profile.filters.target_roles == ("Backend Developer",)
    assert profile.selected_roles[0].source == RoleSource.FILTER_ROLE
