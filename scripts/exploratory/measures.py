from collections import Counter, defaultdict
from statistics import mean

from careermatch.evaluation.experiment import interval, summarize
from careermatch.evaluation.extraction import measure
from careermatch.evaluation.protocol import metrics

METHODS = ("TF-IDF", "E5", "RRF", "legacy", "experimental-1.1.0", "experimental-1.2.0")
HYBRIDS = METHODS[3:]
VARIANTS = ("primary", "sensitivity")
OVERLAP = "synth_blind_15c1_20261129_k7m2_role_22"


def metric_name(key):
    if key == "mrr":
        return "MRR"
    prefix = key.rstrip("0123456789")
    return prefix.upper() + "@" + key[len(prefix) :]


def pools(case, jobs):
    yield "all", case["grades"]
    for lang in ("en", "tr"):
        yield lang, {j["id"]: case["grades"][j["id"]] for j in jobs if j["language"] == lang}


def label_statistics(data):
    candidates = []
    directions = defaultdict(list)
    for case in data["candidates"]:
        detail = {}
        for lang, grades in pools(case, data["jobs"]):
            ideal = metrics(sorted(grades, key=grades.get, reverse=True), grades)
            counts = Counter(grades.values())
            row = dict(
                jobs=len(grades),
                relevant=counts[2] + counts[3],
                grades=[counts[i] for i in range(4)],
                ideal_ceiling={metric_name(k): v for k, v in ideal.items()},
            )
            detail[lang] = row
            direction = "all" if lang == "all" else case["language"] + "_" + lang
            directions[direction].append((case["family"], row))
        candidates.append(
            dict(
                candidate_id=case["id"],
                family=case["family"],
                language=case["language"],
                pools=detail,
            )
        )
    aggregate = {}
    for direction, rows in directions.items():
        aggregate[direction] = dict(
            candidates=len(rows),
            relevant=sum(r["relevant"] for _, r in rows),
            zero_relevant=sum(not r["relevant"] for _, r in rows),
            ideal_ceiling=summarize([dict(family=f, **r["ideal_ceiling"]) for f, r in rows]),
        )
    return dict(per_candidate=candidates, by_direction=aggregate)


def ranking(data, rankings, ceilings):
    directions = defaultdict(lambda: defaultdict(list))
    for case, bound in zip(data["candidates"], ceilings["per_candidate"], strict=True):
        for method, orders in rankings.items():
            order = [r["id"] for r in orders[case["id"]]]
            for lang, grades in pools(case, data["jobs"]):
                values = metrics([j for j in order if j in grades], grades)
                limits = bound["pools"][lang]["ideal_ceiling"]
                if any(v > limits[metric_name(k)] + 1e-12 for k, v in values.items()):
                    raise ValueError("Ranking exceeds reference ceiling")
                direction = "all" if lang == "all" else case["language"] + "_" + lang
                directions[direction][method].append(
                    dict(id=case["id"], family=case["family"], **values)
                )
    return {
        d: {m: dict(per_candidate=rows, macro=summarize(rows)) for m, rows in methods.items()}
        for d, methods in directions.items()
    }


def paired(left, right, protocol):
    def grouped(rows):
        result = defaultdict(list)
        for row in rows:
            result[row["family"]].append(row)
        return {f: summarize(items) for f, items in result.items()}

    a, b = grouped(left), grouped(right)
    if a.keys() != b.keys():
        raise ValueError("Unpaired candidate families")
    return {
        k: interval([a[f][k] - b[f][k] for f in sorted(a)], protocol)
        for k in next(iter(a.values()))
    }


def comparisons(results, plan):
    def compare(v, a, w, b):
        return paired(
            results[v]["all"][a]["per_candidate"],
            results[w]["all"][b]["per_candidate"],
            plan["uncertainty"],
        )

    legacy, old, new = HYBRIDS
    return {
        v: {
            a + " minus " + b: compare(v, a, v, b)
            for a, b in ((old, legacy), (new, legacy), (new, old))
        }
        for v in VARIANTS
    } | {"primary minus sensitivity": {m: compare("primary", m, "sensitivity", m) for m in METHODS}}


def role_metrics(rows, predicted, excluded):
    cases = [(r["primary"], predicted[r["id"]]) for r in rows if r["id"] not in excluded]
    unknown = sum(a is None for a, _ in cases)
    correct = sum(a == b for a, b in cases)
    errors = Counter(
        "missed" if b is None else "false_assignment" if a is None else "wrong_role"
        for a, b in cases
        if a != b
    )
    return dict(
        n=len(cases),
        correct=correct,
        incorrect=len(cases) - correct,
        accuracy=correct / len(cases),
        unknown=unknown,
        abstention=sum(a is None and b is None for a, b in cases) / unknown if unknown else None,
        errors=dict(errors),
    )


def extraction(labels, predicted, excluded):
    gold = {
        (r["id"], g["category"], tuple(sorted(m["skill"] for m in g["mentions"])))
        for r in labels["requirements"]
        for g in r["groups"]
    }
    actual = {
        (uid, g["category"], tuple(sorted(g["skills"])))
        for uid, groups in predicted["requirements"].items()
        for g in groups
    }
    categories = {
        k: measure({g for g in gold if g[1] == k}, {g for g in actual if g[1] == k})
        for k in sorted(
            {g[1] for g in gold | actual}
            | {"required", "preferred", "learning", "not_required", "uncertain", "unclassified"}
        )
    }
    nonrequired = sum(g[1] != "required" for g in gold)
    fp = categories["required"]["fp"]
    years = [(r, predicted["experience"][r["id"]]) for r in labels["experience"]]
    ranges = [(a, b) for a, b in years if a["maximum"] is not None]
    errors = [
        abs(a["minimum"] - b["minimum"])
        for a, b in years
        if a["minimum"] is not None and b["minimum"] is not None
    ]
    return dict(
        groups=measure(gold, actual),
        categories=categories,
        false_mandatory=dict(
            count=fp,
            non_required_gold=nonrequired,
            denominator=max(1, nonrequired),
            rate=fp / max(1, nonrequired),
        ),
        roles={
            s: role_metrics(labels["roles"], predicted["roles"], omit)
            for s, omit in (("all", []), ("without_overlap", excluded))
        },
        experience=dict(
            n=len(years),
            kind_accuracy=mean(a["kind"] == b["kind"] for a, b in years),
            minimum_exact=mean(a["minimum"] == b["minimum"] for a, b in years),
            range_n=len(ranges),
            range_exact=mean(
                a["minimum"] == b["minimum"] and a["maximum"] == b["maximum"] for a, b in ranges
            )
            if ranges
            else None,
            numeric_n=len(errors),
            numeric_mae=mean(errors) if errors else None,
        ),
    )


def coverage(data, rankings):
    evidence = {}
    for method in HYBRIDS:
        rows = []
        for c in data["candidates"]:
            top = rankings[method][c["id"]][:10]
            rows.append(
                dict(
                    id=c["id"],
                    family=c["family"],
                    retrieval_only=mean(r["basis"] == "retrieval_only" for r in top),
                    assessable=mean(bool(r["evaluated"]) for r in top),
                    available_weight=mean(r["weight"] for r in top),
                    **{
                        k: mean(r["components"][k] is not None for r in top)
                        for k in ("skills", "experience", "role")
                    },
                )
            )
        evidence[method] = dict(per_candidate=rows, macro=summarize(rows))
    return evidence
