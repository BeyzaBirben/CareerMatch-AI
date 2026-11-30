from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from careermatch.evaluation.experiment import ordering, summarize
from careermatch.evaluation.holdout import publish
from careermatch.evaluation.protocol import metrics, validate_dataset
from careermatch.evaluation.reference import parse_json
from scripts.exploratory import inputs, measures, profiles, worker


def test_metric_edges_and_family_weighting():
    grades = {"a": 3, "b": 1, "c": 0}
    perfect = metrics(list(grades), grades)
    reversed_ = metrics(list(reversed(grades)), grades)
    assert perfect["p5"] == 0.2 and perfect["ndcg5"] == 1 and perfect["mrr"] == 1
    assert reversed_["mrr"] == 1 / 3 and reversed_["ndcg5"] < 1
    assert metrics(["a"], {"a": 1})["ndcg5"] == 1
    assert metrics(["a"], {"a": 1})["r3"] == metrics(["a"], {"a": 1})["mrr"] == 0
    assert set(metrics(["a"], {"a": 0}).values()) == {0}
    assert ordering({"d": None, "b": 0, "a": 0, "c": 0.25}) == ["c", "a", "b", "d"]
    rows = [dict(family="a", v=1), dict(family="a", v=1), dict(family="b", v=0)]
    assert summarize(rows) == {"v": 0.5}
    protocol = dict(seed=15026, resamples=2000)
    other = [{"family": r["family"], "v": 0} for r in rows]
    a = measures.paired(rows, other, protocol)
    assert a == measures.paired(rows, other, protocol)
    assert a["v"]["mean"] == 0.5 and a["v"]["groups"] == 2
    assert measures.paired(rows, rows, protocol)["v"]["ci95"] == [0, 0]


def test_package_pins_and_safe_paths(tmp_path):
    files = {n: b"{}" for n in inputs.FILES}
    manifest = dict(sha256={k: inputs.sha(v) for k, v in files.items()})
    for name, raw in files.items():
        p = tmp_path / name
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(raw)
    path = tmp_path / "dataset_manifest.json"
    path.write_bytes(inputs.encoded(manifest))
    pin = inputs.sha(path.read_bytes())
    assert inputs.read_package(tmp_path, pin) == (manifest, files)
    with pytest.raises(ValueError, match="manifest digest"):
        inputs.read_package(tmp_path, "0" * 64)
    for name in files:
        (tmp_path / name).write_bytes(b"changed")
        with pytest.raises(ValueError, match="file digest"):
            inputs.read_package(tmp_path, pin)
        (tmp_path / name).write_bytes(files[name])
    name = "sensitivity/annotations.json"
    (tmp_path / name).write_bytes(b"[]")
    manifest["sha256"][name] = inputs.sha(b"[]")
    path.write_bytes(inputs.encoded(manifest))
    with pytest.raises(ValueError, match="extraction files differ"):
        inputs.read_package(tmp_path, inputs.sha(path.read_bytes()))
    manifest["sha256"]["../outside"] = "x"
    path.write_bytes(inputs.encoded(manifest))
    with pytest.raises(ValueError, match="package paths"):
        inputs.read_package(tmp_path, inputs.sha(path.read_bytes()))
    with pytest.raises(ValueError, match="Unsafe"):
        inputs.checked_path(tmp_path / ".." / "escape")


@pytest.mark.parametrize(
    "name", ["../escape", "C:/escape", "/escape", "src/../script", "x\\y", "CON"]
)
def test_unsafe_archive(name):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr(name, b"x")
        with pytest.raises(ValueError, match="Unsafe"):
            list(profiles.safe_members(z))


def test_unapproved_model_and_encoder(tmp_path, monkeypatch):
    bad = tmp_path / "manifest.json"
    bad.write_bytes(b"{}")
    monkeypatch.setattr(inputs, "REVISION", bad)
    with pytest.raises(ValueError, match="manifest mismatch"):
        inputs.model_manifests()
    with pytest.raises(ValueError, match="Unapproved"):
        worker.check_resources(None, SimpleNamespace(real_model=False), {}, None)


@pytest.mark.parametrize("grade", [False, True, 4, -1, 2.5, None])
def test_grade_contract(grade):
    raw = dict(
        version="toy",
        provenance="unit",
        split="development",
        jobs=[dict(id="j", family="job", title="Example", text="Example task", language="en")],
        candidates=[
            dict(
                id="c",
                family="candidate",
                language="en",
                years=None,
                role="Demo",
                text="Example candidate",
                grades={"j": grade},
            )
        ],
    )
    with pytest.raises(ValueError):
        validate_dataset(raw, "development")
    for invalid in ({}, {"other": 1}, {"j": 2, "other": 1}):
        raw["candidates"][0]["grades"] = invalid
        with pytest.raises(ValueError):
            validate_dataset(raw, "development")
    with pytest.raises(ValueError, match="Duplicate"):
        parse_json(b'{"grades":{"j":1,"j":2}}')


def test_transitions_and_blinding():
    a = dict(
        jobs=[dict(id="j", title="Role", text="Description")],
        candidates=[dict(id="c", text="Profile", role="Developer", years=1, grades={"j": 2})],
    )
    b = deepcopy(a)
    b["candidates"][0]["grades"]["j"] = 1
    labels = dict(
        roles=[dict(id="r", text="Title", primary="label")], requirements=[], experience=[]
    )
    source = inputs.scoring_input(a, labels)
    labels["roles"][0]["primary"] = None
    assert source == inputs.scoring_input(b, labels)
    assert "grades" not in source["candidates"][0] and set(source["annotations"]["roles"][0]) == {
        "id",
        "text",
    }
    manifest = dict(
        all_transitions=[dict(old=1, new=2, count=1)],
        changed_pairs=[dict(old=1, new=2, threshold_crossing=True, candidate_id="c", job_id="j")],
    )
    variants = dict(primary=a, sensitivity=b)
    inputs.transitions(variants, manifest)
    with pytest.raises(ValueError, match="Transition"):
        inputs.transitions(dict(primary=b, sensitivity=a), manifest)
    manifest["changed_pairs"][0]["candidate_id"] = "other"
    with pytest.raises(ValueError, match="Changed judgments"):
        inputs.transitions(variants, manifest)
    b["jobs"][0]["text"] = "Different source"
    with pytest.raises(ValueError, match="sources"):
        inputs.transitions(variants, manifest)


def test_publish_competing_and_interrupted(tmp_path):
    output = tmp_path / "result.json"

    def interrupted():
        raise RuntimeError("interrupted")

    with pytest.raises(RuntimeError):
        publish(output, b"x", interrupted)
    assert not list(tmp_path.iterdir())

    def attempt(i):
        try:
            publish(output, str(i).encode(), lambda: None)
            return i
        except FileExistsError:
            return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        winners = [i for i in executor.map(attempt, range(8)) if i is not None]
    assert len(winners) == 1 and output.read_text() == str(winners[0])
    assert list(tmp_path.iterdir()) == [output]
