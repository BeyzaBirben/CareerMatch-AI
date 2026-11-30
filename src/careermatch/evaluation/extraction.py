from collections import Counter, defaultdict
from statistics import mean

from careermatch.evaluation.reference import job, legacy_title
from careermatch.matching.hybrid.enhanced import Experience, title_info


def prf(correct, predicted, gold):
    p = correct / predicted if predicted else 0.0
    r = correct / gold if gold else 0.0
    return {
        "tp": correct,
        "fp": predicted - correct,
        "fn": gold - correct,
        "precision": p,
        "recall": r,
        "f1": 2 * correct / (predicted + gold) if predicted + gold else 0.0,
    }


def measure(gold, predicted):
    return prf(len(gold & predicted), len(predicted), len(gold))


def classes(truth, predictions):
    labels = sorted(set(truth) | set(predictions))
    return {
        key: prf(
            sum(a == b == key for a, b in zip(truth, predictions, strict=True)),
            predictions.count(key),
            truth.count(key),
        )
        for key in labels
    }


def extraction(ranker, data, enhanced):
    gold, pred = set(), set()
    gold_spans, spans = set(), set()
    gold_skills, skills = set(), set()
    confusion = Counter()
    for row in data["requirements"]:
        uid = row["id"]
        for group in row["groups"]:
            names = tuple(sorted(m["skill"] for m in group["mentions"]))
            gold.add((uid, group["category"], names))
            for m in group["mentions"]:
                gold_skills.add((uid, m["skill"]))
                gold_spans.add((uid, m["skill"], m["start"], m["end"]))
        mentions = {
            (m.evidence.start, m.evidence.end): m.name
            for m in ranker.extractor.extract(row["text"]).mentions
        }
        for unit in ranker.interpreter.interpret(job(row["text"])).units:
            pred.add((uid, unit.category, tuple(sorted(unit.skills))))
            for start, end in unit.locations:
                name = mentions[start, end]
                skills.add((uid, name))
                spans.add((uid, name, start, end))
    actual = defaultdict(set)
    expected = defaultdict(set)
    for target, values in [(actual, pred), (expected, gold)]:
        for uid, category, names in values:
            target[uid, names].add(category)
    for key in actual.keys() | expected.keys():
        confusion[
            "+".join(sorted(expected[key])) or "absent", "+".join(sorted(actual[key])) or "absent"
        ] += 1
    categories = {
        label: measure({e for e in gold if e[1] == label}, {e for e in pred if e[1] == label})
        for label in sorted({e[1] for e in gold | pred})
    }
    rt = []
    rp = []
    details = []
    for r in data["roles"]:
        if enhanced:
            role, spec, senior = title_info(ranker.catalog, r["text"])
        else:
            role, spec, senior = legacy_title(ranker.catalog, r["text"]), None, None
        rt.append(r["primary"] or "unknown")
        rp.append(role or "unknown")
        details.append(
            {
                "id": r["id"],
                "actual": role,
                "expected": r["primary"],
                "specialization": spec,
                "seniority": senior,
            }
        )
    et = []
    ep = []
    numeric = []
    exact = []
    ranges = []
    for r in data["experience"]:
        if enhanced:
            value = ranker.interpreter.experience(r["text"], ranker.extractor)
        else:
            parsed = ranker.interpreter.interpret(job(r["text"]))
            value = Experience(
                parsed.experience_scope if parsed.minimum_years is not None else "unknown",
                parsed.minimum_years,
            )
        et.append(r["kind"])
        ep.append(value.kind)
        exact.append(value.minimum == r["minimum"])
        if r["maximum"] is not None:
            ranges.append(value.maximum == r["maximum"] and value.minimum == r["minimum"])
        if r["minimum"] is not None and value.minimum is not None:
            numeric.append(abs(value.minimum - r["minimum"]))
    role_classes = classes(rt, rp)
    assignments = sum(p != "unknown" for p in rp)
    correct = sum(a == b and b != "unknown" for a, b in zip(rt, rp, strict=True))
    mandatory = categories.get("required", prf(0, 0, 0))
    return {
        "groups": measure(gold, pred),
        "categories": categories,
        "macro_f1": mean(x["f1"] for x in categories.values()) if categories else 0.0,
        "skill_detection": measure(gold_skills, skills),
        "spans": measure(gold_spans, spans),
        "alternatives": measure(
            {x for x in gold if len(x[2]) > 1}, {x for x in pred if len(x[2]) > 1}
        ),
        "confusion": [[*k, v] for k, v in sorted(confusion.items())],
        "false_mandatory_rate": mandatory["fp"] / max(1, sum(e[1] != "required" for e in gold)),
        "roles": {
            "accuracy": mean(a == b for a, b in zip(rt, rp, strict=True)),
            "macro_f1": mean(x["f1"] for x in role_classes.values()),
            "per_role": role_classes,
            "assigned_precision": correct / assignments if assignments else 0,
            "incorrect_assignment_rate": (assignments - correct) / len(rt),
            "coverage": assignments / len(rt),
            "examples": details,
        },
        "experience": {
            "kind_accuracy": mean(a == b for a, b in zip(et, ep, strict=True)),
            "minimum_exact": mean(exact),
            "range_exact": mean(ranges) if ranges else None,
            "numeric_mae": mean(numeric) if numeric else None,
            "numeric_comparable": len(numeric),
            "per_kind": classes(et, ep),
        },
    }
