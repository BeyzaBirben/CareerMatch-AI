import copy

from careermatch.planning import PlanningLimits, RoleCatalog
from careermatch.planning.query_optimizer import optimize_queries


def test_optimizer_removes_identical_queries_and_resets_priorities(search_profile, planner):
    queries = planner.build(search_profile).queries
    result = optimize_queries((*queries, *queries), planner.role_catalog, PlanningLimits())
    assert len(result) == len(queries)
    assert [query.priority for query in result] == list(range(1, len(result) + 1))


def test_broad_variant_survives_single_query_budget(search_profile, planner):
    queries = planner.build(search_profile).queries
    result = optimize_queries(queries, planner.role_catalog, PlanningLimits(max_queries=1))
    assert [query.phrase for query in result] == ["Backend Developer"]


def test_only_explicit_equivalence_collapses_distinct_identifiers(search_profile, planner):
    data = planner.role_catalog.model_dump(mode="json")
    original = data["roles"][0]
    clone = copy.deepcopy(original)
    clone.update(
        id="backend_clone",
        title="Backend Clone",
        title_tr=None,
        title_variants=[],
        related_roles=[],
        equivalent_to=original["id"],
    )
    data["roles"].append(clone)
    catalog = RoleCatalog.model_validate(data)
    assert catalog.resolve("Backend Clone").id == original["id"]
    queries = planner.build(search_profile).queries
    duplicate = queries[0].model_copy(update={"role_id": "backend_clone"})
    result = optimize_queries((*queries, duplicate), catalog, PlanningLimits())
    assert len(result) == len(queries)


def test_related_roles_remain_distinct_for_search(candidate, planner):
    from careermatch.planning import SearchPreferences

    profile = planner.prepare(
        candidate,
        SearchPreferences(
            selected_roles=["Backend Developer", "Python Developer"],
        ),
    )
    plan = planner.build(profile)
    assert {query.role_id for query in plan.queries} == {"backend_developer", "python_developer"}
