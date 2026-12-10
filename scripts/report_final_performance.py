import argparse
import csv
import json
from statistics import median

from benchmark_final_performance import OUT, stats


def save_csv(folder, name, rows):
    if not rows:
        raise ValueError(f"Empty table: {name}")
    keys = dict.fromkeys(k for row in rows for k in row)
    path = folder / (name + ".csv")
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(keys))
        writer.writeheader()
        writer.writerows(rows)
    with path.open(encoding="utf-8", newline="") as handle:
        restored = list(csv.DictReader(handle))
    assert len(rows) == len(restored)
    for original, saved in zip(rows, restored, strict=True):
        assert all(str(v) == saved[k] for k, v in original.items() if v is not None)


def report(out, study_run):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    config = json.loads((out / "benchmark_config.json").read_text())
    cases = [tuple(case) for case in config["cases"]]
    if (study_run / "20-cache.json").is_file() and (20, "cache") not in cases:
        cases.append((20, "cache"))
    runs = [
        json.loads(
            ((study_run if case in ("study", "cache") else out) / f"{size}-{case}.json").read_text()
        )
        for size, case in cases
    ]
    if any("error" in run for run in runs):
        raise ValueError("A worker failed. Inspect its raw observations.")
    study = next(run for run in runs if run["case"] == "study")
    scale = [run for run in runs if run["case"] == "scale"]
    folder = out / "tables-and-figures"
    folder.mkdir()
    requests = []
    for run in runs:
        for i, r in enumerate(run["requests"]):
            row = {k: v for k, v in r.items() if not isinstance(v, dict)}
            for group in ("stages", "counts", "cache", "disk", "ids"):
                row.update({group + "_" + k: v for k, v in r.get(group, {}).items()})
            requests.append(dict(case=run["case"], size=run["size"], ordinal=i, **row))
    save_csv(folder, "requests", requests)
    summaries = []
    for run in runs:
        rows = run["requests"]
        for scenario in dict.fromkeys(r["scenario"] for r in rows):
            values = [r["wall"] for r in rows if r["scenario"] == scenario]
            summaries.append(
                dict(case=run["case"], size=run["size"], scenario=scenario, **stats(values))
            )
    save_csv(folder, "latency_statistics", summaries)

    def samples(label):
        return [r for r in study["requests"] if r["scenario"] == label]

    warm = samples("warm")
    recompute = samples("recompute")
    cached = median(r["wall"] for r in warm)
    uncached = median(r["wall"] for r in recompute)
    scale_rows = []
    for run in scale:
        c = run["requests"][0]
        w = [r for r in run["requests"] if r["scenario"] == "warm"]
        scale_rows.append(
            {
                k: c[k]
                for k in (
                    "stored",
                    "fresh_active",
                    "eligible",
                    "selected",
                    "omitted",
                    "ranked",
                    "returned",
                    "selected_fingerprint",
                )
            }
            | {
                "cold": c["wall"],
                "warm": median(r["wall"] for r in w),
                "peak_mib": max(r["peak_rss"] for r in run["requests"]) / 2**20,
                "db_bytes": run["disk_cached"]["db"],
                "vectors": run["disk_cached"]["vectors"],
                "cold_hits": c["cache"]["hits"],
                "warm_hits": w[0]["cache"]["hits"],
                "batch_calls": c["cache"]["encoder_calls"],
                "fresh_ms": 1000 * median(f["wall"] for f in run["freshness"]),
            }
        )
    save_csv(folder, "scalability", scale_rows)
    sequence = samples("sequence")
    concurrency = []
    for wave in study["waves"]:
        concurrency.append(
            {k: wave[k] for k in ("clients", "separate", "wall", "rps")}
            | {
                "success": sum(r["status"] == "success" for r in wave["requests"]),
                "max_queue": max(x["queue"] for x in wave["worker_times"]),
                "peak_mib": max(r["peak_rss"] for r in wave["requests"]) / 2**20,
            }
        )
    save_csv(folder, "concurrency", concurrency)
    save_csv(
        folder,
        "freshness",
        [{"size": run["size"], **row} for run in scale for row in run["freshness"]],
    )
    parse_dir = out / "diagnostics"
    parse_rows = []
    for p in sorted(parse_dir.glob("*.json")):
        if p.stem != "storage":
            parse_rows.extend(
                {k: v for k, v in r.items() if k != "before"} for r in json.loads(p.read_text())
            )
    save_csv(folder, "parsing", parse_rows)

    def plot(name, title, xlabel, ylabel, series, bars=False):
        fig, ax = plt.subplots(figsize=(8.0, 4.3), layout="constrained")
        for label, x, y in series:
            if bars:
                ax.bar(x, y, label=label, color="#28677d")
            else:
                ax.plot(x, y, marker="o", label=label)
        ax.set(xlabel=xlabel, ylabel=ylabel, title=title)
        ax.grid(axis="y", alpha=0.25)
        if len(series) > 1:
            ax.legend()
        for suffix in ("png", "svg"):
            fig.savefig(folder / f"{name}.{suffix}", dpi=150)
        plt.close(fig)

    x = [r["stored"] for r in scale_rows]

    def series(key):
        return [r[key] for r in scale_rows]

    cold20 = [
        run["requests"][0]["wall"]
        for run in runs
        if run["size"] == 20 and run["case"] in ("scale", "cold2", "study")
    ]
    plot(
        "01-cold-warm",
        "20 jobs · local CPU E5",
        "Request state",
        "Median seconds",
        [("", ["Fresh process", "Warm process"], [median(cold20), cached])],
        True,
    )
    plot(
        "02-scaling",
        "Request latency by stored job count",
        "Stored jobs",
        "Seconds",
        [("Cold", x, series("cold")), ("Warm median", x, series("warm"))],
    )
    plot(
        "03-cache",
        "20 jobs · initialized model, identical request",
        "Job-vector path",
        "Median seconds",
        [("", ["Forced recompute", "Compatible cache"], [uncached, cached])],
        True,
    )
    stages = [
        "encoder_initialization",
        "semantic_index",
        "lexical_index",
        "job_interpretation",
        "hybrid_rank",
        "final_validation",
    ]
    values = scale[-2]["requests"][0]["stages"]
    plot(
        "04-stages",
        "500 jobs · selected cold request intervals",
        "Stage",
        "Seconds",
        [
            (
                "",
                ["E5 load", "Job index", "Lexical", "Interpret", "Rank", "Recheck"],
                [values[k] for k in stages],
            )
        ],
        True,
    )
    plot(
        "05-memory",
        "Process lifetime peak working set",
        "Stored jobs",
        "MiB",
        [("", x, series("peak_mib"))],
    )
    plot(
        "06-concurrency",
        "Concurrent requests · 20 cached jobs",
        "Requests / service layout",
        "Wave seconds",
        [
            (
                "",
                ["1/shared", "2/shared", "4/shared", "2/separate"],
                [w["wall"] for w in concurrency],
            )
        ],
        True,
    )
    ix = list(range(1, len(sequence) + 1))
    plot(
        "07-sequential-latency",
        "Thirty synthetic candidates",
        "Request",
        "Seconds",
        [("", ix, [r["wall"] for r in sequence])],
    )
    plot(
        "08-sequential-memory",
        "Memory after each completed request",
        "Request",
        "MiB",
        [
            ("Working set", ix, [r["rss"] / 2**20 for r in sequence]),
            ("Private commit", ix, [r["private"] / 2**20 for r in sequence]),
        ],
    )
    plot(
        "09-freshness",
        "Local validation of unchanged snapshots",
        "Stored jobs",
        "Median milliseconds",
        [("", x, series("fresh_ms"))],
    )
    plot(
        "10-database",
        "SQLite size with compatible job vectors",
        "Stored jobs",
        "MiB",
        [
            ("Jobs and vectors", x, [r["db_bytes"] / 2**20 for r in scale_rows]),
            ("Jobs before embedding", x, [run["disk_before"]["db"] / 2**20 for run in scale]),
        ],
    )
    result = {
        "cold20": stats(cold20),
        "warm20": stats([r["wall"] for r in warm]),
        "recompute20": stats([r["wall"] for r in recompute]),
        "speedup": uncached / cached,
        "reduction": 100 * (uncached - cached) / uncached,
        "sequence": stats([r["wall"] for r in sequence]),
        "scalability": scale_rows,
        "concurrency": concurrency,
    }
    (folder / "summary.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--study-run")
    args = parser.parse_args()
    path = (OUT / args.run_id).resolve()
    study_path = (OUT / (args.study_run or args.run_id)).resolve()
    if any(p.parent != OUT.resolve() for p in (path, study_path)):
        parser.error("Select a local benchmark run.")
    report(path, study_path)
