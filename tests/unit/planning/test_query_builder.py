import json

import pytest

from careermatch.planning import (
    JobSearchPlan,
    PlanningError,
    PlanningErrorCode,
    PlanningLimits,
    PlanningWarning,
    PlanStatus,
    QueryPlanner,
    QueryType,
    RoleCatalog,
    SearchPreferences,
    build_search_plan,
    discovery_payload,
)
from careermatch.schemas import CandidateProfile


def test_specific_query_has_one_approved_core_skill_and_broad_variant(search_profile, planner):
    plan = planner.build(search_profile)
    assert [query.phrase for query in plan.queries] == [
        "Python Backend Developer",
        "Backend Developer",
    ]
    assert plan.queries[0].approved_skill_ids == ("python",)
    assert "CORE_SKILL_QUERY" in plan.queries[0].reason_codes
    assert plan.queries[1].query_type == QueryType.BROAD
    assert [query.priority for query in plan.queries] == [1, 2]


def test_detected_skills_are_not_silently_used_for_queries(planner):
    candidate = CandidateProfile(
        source_file_type="pdf", clean_text="Synthetic", detected_skills=["Python", "FastAPI"]
    )
    preferences = SearchPreferences(selected_roles=["Backend Developer"])
    assert [query.phrase for query in planner.plan(candidate, preferences).queries] == [
        "Backend Developer"
    ]
    approved = SearchPreferences(selected_roles=["Backend Developer"], use_detected_skills=True)
    assert len(planner.plan(candidate, approved).queries) == 2


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        ("Backend Geliştirici", "Backend Geliştirici"),
        ("Veri Analisti", "Veri Analisti"),
        ("Yazılım Mühendisi", "Yazılım Mühendisi"),
    ],
)
def test_turkish_queries_use_controlled_translations(role, expected, candidate, planner):
    plan = planner.plan(candidate, SearchPreferences(selected_roles=[role], query_language="tr"))
    assert any(query.phrase == expected for query in plan.queries)
    assert all(query.language == "tr" for query in plan.queries)


@pytest.mark.parametrize(("language", "prefix"), [("en", "Junior"), ("tr", "Stajyer")])
def test_seniority_only_from_explicit_preferences(language, prefix, candidate, planner):
    seniority = "junior" if language == "en" else "internship"
    plan = planner.plan(
        candidate,
        SearchPreferences(
            selected_roles=["Backend Developer"],
            query_language=language,
            seniority=seniority,
        ),
    )
    assert all(query.phrase.startswith(prefix + " ") for query in plan.queries)
    assert all("EXPLICIT_SENIORITY" in query.reason_codes for query in plan.queries)


def test_repeated_aliases_collapse_to_one_role(candidate, planner):
    plan = planner.plan(
        candidate,
        SearchPreferences(
            selected_roles=["Backend Engineer", "Backend Developer", "Backend Geliştirici"],
        ),
    )
    assert len(plan.queries) == 2
    assert {query.role_id for query in plan.queries} == {"backend_developer"}


def test_multiple_user_roles_preserve_order_and_broad_coverage(candidate, planner):
    plan = planner.plan(
        candidate,
        SearchPreferences(
            selected_roles=["Data Analyst", "Backend Developer"],
        ),
    )
    assert [query.role_id for query in plan.queries] == [
        "data_analyst",
        "data_analyst",
        "backend_developer",
    ]
    assert {query.role_id for query in plan.queries if query.query_type == QueryType.BROAD} == {
        "data_analyst",
        "backend_developer",
    }
    assert PlanningWarning.QUERY_LIMIT_REACHED in plan.warnings


@pytest.mark.parametrize("maximum", [1, 2, 3, 4, 5])
def test_global_query_budget_is_hard(maximum, candidate, planner):
    limited = QueryPlanner(
        taxonomy=planner.taxonomy,
        role_catalog=planner.role_catalog,
        limits=PlanningLimits(max_queries=maximum),
    )
    plan = limited.plan(
        candidate,
        SearchPreferences(
            selected_roles=["Backend Developer", "Python Developer", "Data Analyst"],
        ),
    )
    assert len(plan.queries) <= maximum
    assert any(query.query_type == QueryType.BROAD for query in plan.queries)


@pytest.mark.parametrize(
    "values",
    [
        {"max_queries": 0},
        {"max_queries": 6},
        {"max_queries": True},
        {"max_suggestions": 0},
        {"max_suggestions": 6},
        {"max_phrase_characters": 29},
        {"max_phrase_characters": 121},
        {"max_phrase_characters": True},
    ],
)
def test_invalid_limits_fail_closed(values):
    with pytest.raises(PlanningError):
        PlanningLimits(**values)


def test_no_roles_yields_incomplete_plan_and_no_outgoing_payload(candidate, planner):
    plan = planner.plan(candidate)
    assert plan.status == PlanStatus.NEEDS_ROLE_SELECTION
    assert plan.queries == ()
    with pytest.raises(PlanningError) as error:
        plan.to_discovery_payload()
    assert error.value.code == PlanningErrorCode.PLAN_NOT_READY


def test_empty_skills_do_not_invent_roles_but_allow_manual_selection(planner):
    candidate = CandidateProfile(source_file_type="docx", clean_text="Synthetic education")
    incomplete = planner.plan(candidate)
    assert incomplete.status == PlanStatus.INSUFFICIENT_INFORMATION
    assert incomplete.suggested_roles == ()
    selected = planner.plan(candidate, SearchPreferences(selected_roles=["Data Analyst"]))
    assert selected.status == PlanStatus.READY
    assert [query.phrase for query in selected.queries] == ["Data Analyst"]


def test_no_duplicate_skill_when_already_in_title(planner):
    candidate = CandidateProfile(
        source_file_type="pdf", clean_text="Synthetic", confirmed_skills=["Python"]
    )
    plan = planner.plan(candidate, SearchPreferences(selected_roles=["Python Developer"]))
    assert [query.phrase for query in plan.queries] == ["Python Developer"]


def test_supporting_skill_query_has_safe_explanation(planner):
    candidate = CandidateProfile(
        source_file_type="pdf", clean_text="Synthetic", confirmed_skills=["PostgreSQL"]
    )
    plan = planner.plan(candidate, SearchPreferences(selected_roles=["Backend Developer"]))
    assert plan.queries[0].phrase == "PostgreSQL Backend Developer"
    assert "SUPPORTING_SKILL_QUERY" in plan.queries[0].reason_codes


def test_unknown_role_is_safe_invalid_preferences(candidate, planner):
    plan = planner.plan(candidate, {"selected_roles": ["PRIVATE_SENTINEL"]})
    assert plan.status == PlanStatus.INVALID_PREFERENCES
    assert "PRIVATE_SENTINEL" not in plan.model_dump_json()


def test_short_phrase_limit_is_enforced(candidate, planner):
    profile = planner.prepare(candidate, SearchPreferences(selected_roles=["Backend Developer"]))
    plan = build_search_plan(
        profile,
        role_catalog=planner.role_catalog,
        taxonomy=planner.taxonomy,
        limits=PlanningLimits(max_phrase_characters=30),
    )
    assert all(len(query.phrase) <= 30 for query in plan.queries)
    assert any(query.phrase == "Backend Developer" for query in plan.queries)


def test_public_and_outgoing_serialization_do_not_include_cv_or_uuid(
    candidate, planner, caplog, capsys
):
    profile = planner.prepare(candidate, SearchPreferences(selected_roles=["Backend Developer"]))
    plan = planner.build(profile)
    payload = plan.to_discovery_payload()
    assert set(payload) == {"queries", "filters"}
    assert "suggested_roles" not in payload
    serialized = plan.model_dump_json() + json.dumps(payload) + repr(plan)
    for private in (
        str(candidate.profile_id),
        candidate.clean_text,
        "fictional@example.invalid",
        "+90 555",
        "Fictional University",
    ):
        assert private not in serialized
    assert not caplog.text
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("phrase", "PRIVATE_SENTINEL"),
        ("approved_skill_keywords", ("PRIVATE_SENTINEL",)),
        ("reason_codes", ("PRIVATE_SENTINEL",)),
        ("approved_skill_ids", ("unknown_skill",)),
        ("role_id", "unknown_role"),
    ],
)
def test_dispatch_rejects_tampered_components(field, value, search_profile, planner):
    plan = planner.build(search_profile)
    query = plan.queries[0].model_copy(update={field: value})
    forged = plan.model_copy(update={"queries": (query, *plan.queries[1:])})
    with pytest.raises(PlanningError) as error:
        discovery_payload(forged, role_catalog=planner.role_catalog, taxonomy=planner.taxonomy)
    assert "PRIVATE_SENTINEL" not in str(error.value)


def test_builder_revalidates_unchecked_profile_copies(search_profile, planner):
    forged = search_profile.model_copy(update={"confirmed_skill_ids": ("private_sentinel",)})
    with pytest.raises(PlanningError):
        planner.build(forged)


def test_version_mismatch_rejected(search_profile, planner):
    forged = search_profile.model_copy(update={"role_catalog_version": "1.1.0"})
    with pytest.raises(PlanningError) as error:
        planner.build(forged)
    assert error.value.code == PlanningErrorCode.VERSION_MISMATCH


def test_determinism_and_plan_round_trip(search_profile, planner):
    first = planner.build(search_profile)
    assert first == planner.build(search_profile)
    assert JobSearchPlan.model_validate_json(first.model_dump_json()) == first


def test_optional_turkish_title_falls_back_to_english(candidate, planner):
    data = planner.role_catalog.model_dump(mode="json")
    data["roles"][0]["title_tr"] = None
    custom = QueryPlanner(taxonomy=planner.taxonomy, role_catalog=RoleCatalog.model_validate(data))
    plan = custom.plan(
        candidate, SearchPreferences(selected_roles=["Backend Developer"], query_language="tr")
    )
    assert any(query.phrase == "Backend Developer" for query in plan.queries)
