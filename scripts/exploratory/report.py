import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .inputs import OUTPUT, checked_path, require
from .measures import HYBRIDS, METHODS, metric_name


def tables(result):
    ranking, directions, cases, ceilings = [], [], [], []
    for variant, analyses in result["metrics"].items():
        for direction, methods in analyses.items():
            bound = result["ceilings"][variant]["by_direction"][direction]
            ceilings.append(
                dict(
                    variant=variant,
                    direction=direction,
                    **{k: v for k, v in bound.items() if k != "ideal_ceiling"},
                    **bound["ideal_ceiling"],
                )
            )
            for method, stats in methods.items():
                row = dict(
                    variant=variant,
                    direction=direction,
                    method=method,
                    candidate_families=bound["candidates"],
                    relevant_pairs=bound["relevant"],
                    zero_relevant_candidates=bound["zero_relevant"],
                    **{k + " ceiling": v for k, v in bound["ideal_ceiling"].items()},
                    **{metric_name(k): v for k, v in stats["macro"].items()},
                )
                (ranking if direction == "all" else directions).append(row)
                if direction == "all":
                    cases.extend(
                        dict(
                            variant=variant,
                            method=method,
                            id=c["id"],
                            family=c["family"],
                            **{
                                metric_name(k): v for k, v in c.items() if k not in ("id", "family")
                            },
                        )
                        for c in stats["per_candidate"]
                    )
    yield "overall", ranking
    yield "language", directions
    yield "per_candidate", cases
    yield "theoretical_ceilings", ceilings
    ext = result["extraction"]
    for name, key in (
        ("requirements", "groups"),
        ("false_mandatory", "false_mandatory"),
        ("experience", "experience"),
    ):
        yield name, [dict(method=m, **ext[m][key]) for m in HYBRIDS]
    yield (
        "requirement_categories",
        [
            dict(method=m, category=k, **values)
            for m in HYBRIDS
            for k, values in ext[m]["categories"].items()
        ],
    )
    yield (
        "roles",
        [
            dict(
                method=m,
                subset=k,
                **{n: v for n, v in values.items() if n != "errors"},
                **{
                    e: values["errors"].get(e, 0)
                    for e in ("missed", "false_assignment", "wrong_role")
                },
            )
            for m in HYBRIDS
            for k, values in ext[m]["roles"].items()
        ],
    )
    yield "evidence", [dict(method=m, **result["evidence"][m]["macro"]) for m in HYBRIDS]
    for scope in ("method_comparisons", "reference_sensitivity"):
        rows = []
        for variant, contrasts in result["paired"].items():
            if (variant == "primary minus sensitivity") != (scope == "reference_sensitivity"):
                continue
            for contrast, stats in contrasts.items():
                for k, r in stats.items():
                    rows.append(
                        dict(
                            variant=variant,
                            contrast=contrast,
                            metric=metric_name(k),
                            mean=r["mean"],
                            lower=r["ci95"][0],
                            upper=r["ci95"][1],
                            families=r["groups"],
                        )
                    )
        yield scope, rows


def draw(ax, name, rows):
    if name in ("method_comparisons", "reference_sensitivity"):
        rows = [r for r in rows if r["metric"] == "NDCG@5"]
        for i, r in enumerate(rows):
            ax.plot([r["lower"], r["upper"]], [i, i], color="#537588")
            ax.scatter(r["mean"], i, color="#205576")
        ax.axvline(0, color="grey", linewidth=0.8)
        ax.set_yticks(range(len(rows)), [r["variant"] + " · " + r["contrast"] for r in rows])
        ax.set_xlabel("Paired NDCG@5 difference (95% family bootstrap interval)")
        return
    if name in ("language", "per_candidate", "requirement_categories"):
        index, metric = {
            "language": ("direction", "NDCG@5"),
            "per_candidate": ("id", "NDCG@5"),
            "requirement_categories": ("category", "f1"),
        }[name]
        labels = sorted({(r.get("variant", ""), r[index]) for r in rows})
        methods = [m for m in METHODS if any(r["method"] == m for r in rows)]
        values = {(r.get("variant", ""), r[index], r["method"]): r[metric] for r in rows}
        matrix = [[values.get((*label, m), float("nan")) for m in methods] for label in labels]
        pic = ax.imshow(matrix, aspect="auto", vmin=0, vmax=1, cmap="Blues")
        ax.figure.colorbar(pic, ax=ax, label=metric.upper())
        ax.set_xticks(range(len(methods)), methods, rotation=25, ha="right")
        ax.set_yticks(range(len(labels)), [" ".join(k).strip() for k in labels], fontsize=8)
        return
    keys = {
        "overall": ["NDCG@5", "P@5"],
        "theoretical_ceilings": ["NDCG@5", "P@5"],
        "requirements": ["precision", "recall", "f1"],
        "false_mandatory": ["rate"],
        "roles": ["accuracy"],
        "experience": ["kind_accuracy", "minimum_exact", "range_exact"],
        "evidence": [
            "retrieval_only",
            "available_weight",
            "assessable",
            "skills",
            "experience",
            "role",
        ],
    }[name]
    for i, k in enumerate(keys):
        ax.barh(
            [n + (i - (len(keys) - 1) / 2) * 0.8 / len(keys) for n in range(len(rows))],
            [r[k] if r[k] is not None else float("nan") for r in rows],
            height=0.8 / len(keys),
            label=k.replace("_", " ").capitalize() if "@" not in k else k,
        )
    ax.set_yticks(
        range(len(rows)),
        [
            " · ".join(
                str(r[k])
                for k in ("variant", "method", "subset", "direction")
                if k in r and r[k] != "all"
            )
            for r in rows
        ],
    )
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=min(3, len(keys)))
    ax.set_xlabel(
        "False required groups per non-required gold group"
        if name == "false_mandatory"
        else "Score or proportion"
    )


def export(result, target, *, synthetic=False):
    target = checked_path(target)
    require(not target.exists(), "Report already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    label = "Synthetic self-test" if synthetic else "Frozen exploratory evaluation"
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "report"
        stage.mkdir()
        for name, rows in tables(result):
            with (stage / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["study", *rows[0]])
                writer.writeheader()
                writer.writerows(dict(study=label, **r) for r in rows)
            with plt.rc_context({"svg.hashsalt": "exploratory-1"}):
                fig, ax = plt.subplots(
                    figsize=(11, 10 if name == "per_candidate" else 6), layout="constrained"
                )
                try:
                    draw(ax, name, rows)
                    ax.set_title(label + "\n" + name.replace("_", " ").title())
                    for ext in ("png", "svg"):
                        fig.savefig(
                            stage / (name + "." + ext),
                            dpi=150,
                            metadata={"Date": None} if ext == "svg" else None,
                        )
                finally:
                    plt.close(fig)
        checked_path(target)
        stage.rename(target)


def report():
    from .result import verify

    export(verify(), OUTPUT / "report")
