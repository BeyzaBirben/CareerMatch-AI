import copy
import json
from pathlib import Path

import pytest

from careermatch.skills import TaxonomyError, load_taxonomy
from careermatch.skills.taxonomy import DEFAULT_TAXONOMY

pytestmark = pytest.mark.usefixtures("offline_network")


def test_versioned_taxonomy_is_complete_and_cwd_independent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    taxonomy = load_taxonomy()
    assert taxonomy.version == "1.0.0"
    assert len(taxonomy.skills) == 101
    assert len({skill.id for skill in taxonomy.skills}) == 101
    assert len({skill.category for skill in taxonomy.skills}) == 7
    assert sum(len(skill.all_aliases) for skill in taxonomy.skills) == 211


@pytest.mark.parametrize(
    "kind",
    [
        "duplicate_id",
        "duplicate_name",
        "missing_name",
        "invalid_category",
        "alias_collision",
        "empty_alias",
        "wrong_type",
        "unknown_target",
        "cycle",
        "implicit_overlap",
        "missing_version",
    ],
)
def test_invalid_taxonomies_fail_without_echoing_configuration(
    kind: str,
    tmp_path: Path,
) -> None:
    payload = json.loads(DEFAULT_TAXONOMY.read_text("utf-8"))
    if kind == "duplicate_id":
        payload["skills"].append(copy.deepcopy(payload["skills"][0]))
    elif kind == "duplicate_name":
        payload["skills"][1]["name"] = payload["skills"][0]["name"]
    elif kind == "missing_name":
        del payload["skills"][0]["name"]
    elif kind == "invalid_category":
        payload["skills"][0]["category"] = "PRIVATE_SENTINEL"
    elif kind == "alias_collision":
        payload["skills"][1]["aliases"].append("Python")
    elif kind == "empty_alias":
        payload["skills"][0]["aliases"].append(" ")
    elif kind == "wrong_type":
        payload["skills"][0]["aliases"] = "Python"
    elif kind == "unknown_target":
        payload["skills"][0]["suppresses"] = ["unknown"]
    elif kind == "cycle":
        payload["skills"][0]["suppresses"] = ["java"]
        payload["skills"][1]["suppresses"] = ["python"]
    elif kind == "implicit_overlap":
        next(skill for skill in payload["skills"] if skill["id"] == "react_native")[
            "suppresses"
        ] = []
    else:
        del payload["version"]
    path = tmp_path / "taxonomy.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(TaxonomyError) as raised:
        load_taxonomy(path)
    assert "PRIVATE_SENTINEL" not in str(raised.value)


def test_missing_and_malformed_taxonomy_files(tmp_path: Path) -> None:
    with pytest.raises(TaxonomyError):
        load_taxonomy(tmp_path / "missing.json")
    path = tmp_path / "invalid.json"
    path.write_text("invalid PRIVATE_SENTINEL", encoding="utf-8")
    with pytest.raises(TaxonomyError) as raised:
        load_taxonomy(path)
    assert "PRIVATE_SENTINEL" not in str(raised.value)
