import csv
from collections import Counter
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def table(path, rows):
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as stream:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def plot(out, name, title, xlabel, series):
    fig, ax = plt.subplots(figsize=(8.6, max(3, 0.47 * len(series) + 1.4)), layout="constrained")
    labels = list(series)
    values = list(series.values())
    y = np.arange(len(labels))
    ax.barh(y, values, color="#336a86")
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.bar_label(ax.containers[0], fmt="%.3g", padding=3, fontsize=8)
    ax.margins(x=0.15)
    ax.spines[["top", "right"]].set_visible(False)
    finish(fig, out, name)


def finish(fig, out, name):
    for ext in ("png", "svg"):
        fig.savefig(out / (name + "." + ext), dpi=170)
    plt.close(fig)


def report(r, out):
    out.mkdir(parents=True, exist_ok=True)
    models = r["models"]
    primary = ["A_tfidf", "B_e5", "C_rrf", "D_legacy", "E_enhanced", r["selection"]["candidate"]]
    table(out / "ranking.csv", [{"method": k, **v} for k, v in models.items()])
    table(
        out / "per_candidate.csv",
        [dict(method=k, **row) for k, v in r["per_candidate"].items() for row in v],
    )
    table(
        out / "language.csv",
        [
            dict(direction=d, method=k, **v)
            for d, ms in r["language"].items()
            for k, v in ms.items()
        ],
    )
    table(
        out / "extraction.csv",
        [
            dict(profile=p, category=k, **v)
            for p, e in r["extraction"].items()
            for k, v in e["categories"].items()
        ],
    )
    table(
        out / "roles.csv",
        [
            dict(profile=p, role=k, **v)
            for p, e in r["extraction"].items()
            for k, v in e["roles"]["per_role"].items()
        ],
    )
    table(out / "folds.csv", r["development_weight_folds"])
    fig, ax = plt.subplots(figsize=(10, 4.5), layout="constrained")
    for i, k in enumerate(("p5", "r10", "mrr", "ndcg5")):
        ax.bar(
            np.arange(len(primary)) + (i - 1.5) * 0.19,
            [models[m][k] for m in primary],
            0.19,
            label=k.upper(),
        )
    ax.set_xticks(range(len(primary)), primary)
    ax.set_ylim(0, 1.12)
    ax.legend(ncols=4)
    ax.set_ylabel("Family macro mean")
    ax.set_title("Ranking comparison on synthetic development families")
    finish(fig, out, "01-ranking")
    plot(
        out,
        "02-extraction",
        "Exact typed requirement groups",
        "Development score",
        {
            p + " " + k: e["groups"][k]
            for p, e in r["extraction"].items()
            for k in ("precision", "recall", "f1")
        },
    )
    cf = r["extraction"]["enhanced"]["confusion"]
    cats = sorted({name for a, b, _ in cf for name in (a, b)})
    matrix = np.zeros((len(cats), len(cats)), dtype=int)
    for a, b, v in cf:
        matrix[cats.index(a), cats.index(b)] = v
    fig, ax = plt.subplots(figsize=(8, 6), layout="constrained")
    ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(range(len(cats)), cats, rotation=35, ha="right")
    ax.set_yticks(range(len(cats)), cats)
    ax.set_xlabel("Predicted group")
    ax.set_ylabel("Annotated group")
    for (i, j), v in np.ndenumerate(matrix):
        ax.text(
            j,
            i,
            str(v),
            ha="center",
            va="center",
            color="white" if v > matrix.max() / 2 else "black",
        )
    ax.set_title("Requirement group confusion on development passages")
    finish(fig, out, "03-confusion")
    plot(
        out,
        "04-role",
        "Title interpretation on development examples",
        "Score",
        {
            p + " " + k: e["roles"][k]
            for p, e in r["extraction"].items()
            for k in ("accuracy", "macro_f1", "coverage")
        },
    )
    plot(
        out,
        "05-language",
        "Ranking by candidate and job language",
        "NDCG@5",
        {
            d + " / " + m: v[m]["ndcg5"]
            for d, v in r["language"].items()
            for m in ("D_legacy", "E_enhanced")
        },
    )
    plot(
        out,
        "06-ablation",
        "Component ablation on development data",
        "NDCG@5",
        {
            k: v["ndcg5"]
            for k, v in models.items()
            if k.startswith(("no_", "legacy_")) or k == "E_enhanced"
        },
    )
    plot(
        out,
        "07-weights",
        "Predeclared development weight grid",
        "NDCG@5",
        {k: v["ndcg5"] for k, v in models.items() if k.startswith("weights_")},
    )
    plot(
        out,
        "08-contacts",
        "Effect of paired synthetic contact substitutions",
        "Maximum absolute score change",
        {k: v["max_delta"] for k, v in r["stability"].items()},
    )
    plot(
        out,
        "09-coverage",
        "Evidence availability among the first ten jobs",
        "Mean fraction",
        {
            p + " " + k: v[k]
            for p, v in r["coverage_top10"].items()
            for k in ("retrieval_only", "skills", "experience", "role")
        },
    )
    times = r["timing"]
    plot(
        out,
        "10-runtime",
        "Initialization and already-indexed CPU ranking",
        "Seconds (different operation scopes)",
        {
            "TF-IDF artifact load": times["tfidf_load"],
            "E5 initialization": times["e5_load"],
            **{
                p + " warm rank (median)": times["warm"][p + "_rank_complete"]["median"]
                for p in ("legacy", "enhanced")
            },
        },
    )
    paired = r["paired"]
    fig, ax = plt.subplots(figsize=(7.8, 4), layout="constrained")
    ax.hist(paired["differences"], bins=10, color="#336a86")
    ax.axvline(0, color="black", lw=1)
    ax.axvline(paired["mean"], color="#bd521f")
    ax.set_xlabel("Selected minus legacy NDCG@5")
    ax.set_ylabel("Candidate families")
    ax.set_title(
        f"Paired development effect (95% bootstrap CI {paired['ci95'][0]:.3f} "
        f"to {paired['ci95'][1]:.3f})"
    )
    finish(fig, out, "11-paired")
    failures = Counter()
    for c in r["cases"]:
        for item in c["evidence"]["enhanced"][:5]:
            if item["grade"] < 2:
                failures[item["basis"]] += 1
    if failures:
        plot(
            out,
            "12-errors",
            "Weak or irrelevant top-five results",
            "Number of candidate–job pairs",
            dict(failures),
        )
    table(out / "coverage.csv", [dict(profile=k, **v) for k, v in r["coverage_top10"].items()])
    table(out / "stability.csv", [dict(profile=k, **v) for k, v in r["stability"].items()])
    selected = r["selection"]["candidate"]
    cohort = []
    for field in ("role", "years"):
        for value in sorted({str(c[field]) for c in r["cases"]}):
            keys = {c["id"] for c in r["cases"] if str(c[field]) == value}
            rows = [v for v in r["per_candidate"][selected] if v["id"] in keys]
            cohort.append(
                dict(
                    field=field,
                    value=value,
                    candidates=len(rows),
                    ndcg5=mean(v["ndcg5"] for v in rows),
                )
            )
    table(out / "development_cohorts.csv", cohort)
