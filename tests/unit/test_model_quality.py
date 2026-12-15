from copy import deepcopy
from types import SimpleNamespace

import pytest

from careermatch.evaluation.annotations import annotations
from careermatch.evaluation.protocol import Dataset, dataset, distinct, metrics
from careermatch.evaluation.reference import FIXTURES, job
from careermatch.matching.hybrid.enhanced import (
    EnhancedInterpreter,
    catalogs,
    experience,
    matching_text,
    title_info,
)
from careermatch.matching.hybrid.requirements import ResearchRequirementInterpreter
from careermatch.skills import SkillExtractor


@pytest.fixture(scope="module")
def enhanced():
    taxonomy, catalog = catalogs()
    return EnhancedInterpreter(SkillExtractor(taxonomy)), catalog


def test_threshold_full_pool_and_short_k():
    result = metrics(["weak", "good", "none"], {"weak": 1, "good": 3, "none": 0})
    assert result["mrr"] == 0.5 and result["p5"] == 0.2 and result["r10"] == 1
    assert 0 < result["ndcg5"] < 1
    assert metrics(["x"], {"x": 0})["ndcg5"] == 0
    with pytest.raises(ValueError):
        metrics(["good", "good"], {"good": 3, "bad": 0})


def test_protocol_validation():
    data = dataset(FIXTURES / "development.json", "development")
    assert len(data["jobs"]) == 20 and len(data["candidates"]) == 16
    assert len(annotations(FIXTURES / "annotations.json", "development")["requirements"]) == 32
    with pytest.raises(ValueError):
        dataset(FIXTURES / "development.json", "holdout")
    for value in (True, 4, -1):
        altered = deepcopy(data)
        altered["candidates"][0]["grades"]["vault"] = value
        with pytest.raises(ValueError):
            Dataset.model_validate(altered)
    del data["candidates"][0]["grades"]["vault"]
    with pytest.raises(ValueError):
        Dataset.model_validate(data)


@pytest.mark.parametrize(
    "other",
    [
        ("A", "f2", "A completely different passage."),
        ("B", "f", "Bambaşka bir örnek."),
        ("B", "f2", "Name: B\nBuilt a scalable index for remote replicas."),
        ("B", "f2", "Built a scalable index for remote replica."),
    ],
)
def test_splits(other):
    first = SimpleNamespace(
        id="A", family="f", text="Name: A\nBuilt a scalable index for remote replicas."
    )
    with pytest.raises(ValueError):
        distinct([first], [SimpleNamespace(id=other[0], family=other[1], text=other[2])])


def test_headers_offsets_alternatives_and_boundaries(enhanced):
    interpreter, _ = enhanced
    text = "What you bring:\n  - Python or Java\nBonus points: Playwright\nTraining:\n- React"
    req = interpreter.interpret(job(text))
    assert [(u.category, u.skills) for u in req.units] == [
        ("required", ("Python", "Java")),
        ("preferred", ("Playwright",)),
        ("learning", ("React",)),
    ]
    for u in req.units:
        assert tuple(text[a:b] for a, b in u.locations) == u.skills
    old = ResearchRequirementInterpreter(SkillExtractor()).interpret(job(text))
    assert not any("Playwright" in u.skills for u in old.units)
    assert not interpreter.interpret(job("")).units


@pytest.mark.parametrize(
    ("text", "kind", "minimum"),
    [
        ("En az iki yıl Java deneyimi.", "specific", 2),
        ("Three to five years of professional experience.", "general", 3),
        ("Tercihen 5 yıl deneyim.", "preferred", 5),
        ("Diploma veya 3 yıl mesleki deneyim.", "alternative", 3),
        ("The founder opened the office 3 years ago.", "unknown", None),
        ("Senior Developer", "unknown", None),
    ],
)
def test_scoped_experience(enhanced, text, kind, minimum):
    interpreter, _ = enhanced
    result = experience(text, interpreter.extractor)
    assert (result.kind, result.minimum) == (kind, minimum)
    if kind != "general":
        parsed = interpreter.interpret(job(text))
        assert parsed.minimum_years is None or parsed.experience_scope != "general"


def test_title_abstention_and_contact_text(enhanced):
    _, catalog = enhanced
    assert title_info(catalog, "Staff Software Engineer — Storage") == (
        "software_engineer",
        "Storage",
        "Staff",
    )
    assert title_info(catalog, "Principal Civil Engineer")[0] is None
    assert title_info(catalog, "Senior Backend Software Engineer")[0] == "backend_developer"
    technical = "Maintained Rust and Go services with GitHub Actions."
    assert matching_text("Name: May Stone\nEmail: a@example.invalid\n" + technical) == technical
    assert matching_text(technical) == technical


def test_manifest_rejects_changed_state(monkeypatch, tmp_path):
    from careermatch.evaluation import freeze
    from careermatch.evaluation.reference import save

    target = tmp_path / "manifest.json"
    save(target, {"stage": "frozen-development", "state": {"source": "old"}})
    monkeypatch.setattr(freeze, "FROZEN", target)
    monkeypatch.setattr(freeze, "state", lambda: {"source": "new"})
    with pytest.raises(ValueError, match="Frozen code"):
        freeze.verify()
