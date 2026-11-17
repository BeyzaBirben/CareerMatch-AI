import copy
import json

import pytest
from pydantic import ValidationError

from careermatch.planning import PlanningError, PlanningErrorCode, RoleCatalog, load_role_catalog


def test_catalog_is_versioned_and_references_existing_skills(planner):
    catalog = planner.role_catalog
    assert catalog.version == catalog.taxonomy_version == "1.0.0"
    assert len(catalog.roles) == 25
    assert len({role.category for role in catalog.roles}) == 10
    catalog.validate_taxonomy(planner.taxonomy)
    assert all(role.version == catalog.version for role in catalog.roles)


@pytest.mark.parametrize(
    "title",
    [
        "Backend Developer",
        "backend engineer",
        "Backend Geliştirici",
        "backend_developer",
        "  BACKEND Developer  ",
    ],
)
def test_resolves_controlled_english_turkish_and_identifier(title, planner):
    assert planner.role_catalog.resolve(title).id == "backend_developer"


@pytest.mark.parametrize("title", ["John Doe", "Senior Backend Developer", "", "x" * 121])
def test_rejects_uncontrolled_roles(title, planner):
    with pytest.raises(PlanningError):
        planner.role_catalog.resolve(title)


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate_id",
        "duplicate_title",
        "duplicate_variant",
        "empty_title",
        "unknown_category",
        "unknown_related",
        "asymmetric",
        "self_related",
        "unsupported_version",
        "role_version",
        "equivalence_cycle",
        "contradiction",
        "duplicate_group",
        "duplicate_group_skill",
        "overlap_support",
        "ambiguous_variant",
    ],
)
def test_catalog_rejects_invalid_definitions(mutation, planner):
    data = copy.deepcopy(planner.role_catalog.model_dump(mode="json"))
    first, second = data["roles"][:2]
    if mutation == "duplicate_id":
        second["id"] = first["id"]
    elif mutation == "duplicate_title":
        second["title"] = first["title"]
    elif mutation == "duplicate_variant":
        first["title_variants"] *= 2
    elif mutation == "empty_title":
        first["title"] = " "
    elif mutation == "unknown_category":
        first["category"] = "fictional"
    elif mutation == "unknown_related":
        first["related_roles"] = ["unknown_role"]
    elif mutation == "asymmetric":
        first["related_roles"] = []
    elif mutation == "self_related":
        first["related_roles"].append(first["id"])
    elif mutation == "unsupported_version":
        data["version"] = "2.0.0"
    elif mutation == "role_version":
        first["version"] = "1.1.0"
    elif mutation == "equivalence_cycle":
        clone = copy.deepcopy(first)
        clone.update(
            id="backend_clone",
            title="Backend Clone",
            title_tr=None,
            title_variants=[],
            related_roles=[],
            equivalent_to=first["id"],
        )
        first["equivalent_to"] = clone["id"]
        data["roles"].append(clone)
    elif mutation == "contradiction":
        first["equivalent_to"] = second["id"]
    elif mutation == "duplicate_group":
        first["core_groups"].append(copy.deepcopy(first["core_groups"][0]))
    elif mutation == "duplicate_group_skill":
        first["core_groups"][0]["skill_ids"] *= 2
    elif mutation == "overlap_support":
        first["supporting_skills"].append(first["core_groups"][0]["skill_ids"][0])
    elif mutation == "ambiguous_variant":
        second["title_variants"].append(first["title"].upper())
    with pytest.raises(ValidationError):
        RoleCatalog.model_validate(data)


def test_unknown_skill_reference_is_rejected(planner, tmp_path):
    data = planner.role_catalog.model_dump(mode="json")
    data["roles"][0]["core_groups"][0]["skill_ids"] = ["fictional_skill"]
    path = tmp_path / "roles.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(PlanningError) as error:
        load_role_catalog(path, taxonomy=planner.taxonomy)
    assert error.value.code == PlanningErrorCode.INVALID_CATALOG


@pytest.mark.parametrize("contents", ["{", "[]", "null", '{"version":"SECRET_SENTINEL"}'])
def test_invalid_json_and_structure_errors_are_safe(contents, tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(PlanningError) as error:
        load_role_catalog(path)
    assert "SECRET_SENTINEL" not in str(error.value) + str(error.value.to_public_dict())


def test_missing_catalog_is_safe(tmp_path):
    with pytest.raises(PlanningError) as error:
        load_role_catalog(tmp_path / "private-sentinel.json")
    assert error.value.code == PlanningErrorCode.CATALOG_UNAVAILABLE
    assert "private-sentinel" not in str(error.value)


def test_oversized_catalog_is_rejected(tmp_path):
    path = tmp_path / "large.json"
    path.write_text(" " * (256 * 1024 + 1), encoding="utf-8")
    with pytest.raises(PlanningError) as error:
        load_role_catalog(path)
    assert error.value.code == PlanningErrorCode.INVALID_CATALOG


def test_taxonomy_version_must_match(planner):
    data = planner.role_catalog.model_dump()
    data["taxonomy_version"] = "0.0.0"
    with pytest.raises(PlanningError) as error:
        RoleCatalog.model_validate(data).validate_taxonomy(planner.taxonomy)
    assert error.value.code == PlanningErrorCode.VERSION_MISMATCH
