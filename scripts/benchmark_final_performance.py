import argparse
import ctypes
import importlib.metadata
import json
import math
import multiprocessing
import os
import platform
import random
import shutil
import statistics
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/final-performance"
NOW = datetime(2026, 12, 1, tzinfo=UTC)
SEED = 1605
SIZES = (3, 20, 50, 100, 250, 500, 501)
ROLES = (
    ("Backend Developer", "Python or Java", "FastAPI"),
    ("Frontend Developer", "React", "TypeScript"),
    ("Full Stack Developer", "SQL", "JavaScript"),
    ("Mobile Developer", "Kotlin", "Swift"),
    ("Data Engineer", "SQL", "Python"),
    ("Machine Learning Engineer", "Python", "PyTorch"),
    ("Infrastructure Engineer", "Docker", "Kubernetes"),
    ("QA Engineer", "Selenium", "Git"),
)


def stats(values):
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "min": ordered[0],
        "max": ordered[-1],
        "median": statistics.median(ordered),
        "mean": statistics.mean(ordered),
        "sd": statistics.stdev(ordered) if len(ordered) > 1 else None,
        "p95": ordered[math.ceil(len(ordered) * 0.95) - 1] if len(ordered) >= 20 else None,
    }


def memory(pid=None):
    if os.name != "nt":
        return {}
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("faults", wintypes.DWORD),
            *(
                (k, ctypes.c_size_t)
                for k in ("peak_ws", "ws", "qp", "q", "np", "n", "page", "peak_page", "private")
            ),
        ]

    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x410, False, pid or os.getpid())
    if not handle:
        return {}
    try:
        c = Counters()
        c.cb = ctypes.sizeof(c)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            wintypes.HANDLE(handle), ctypes.byref(c), c.cb
        ):
            return {}
        return {"rss": c.ws, "peak_rss": c.peak_ws, "private": c.private}
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def listing(i, suffix="", observed=NOW):
    from careermatch.providers.jobicy.config import TURKEY_TECH
    from careermatch.providers.jobicy.normalizer import normalize_jobicy
    from careermatch.schemas import SourceState

    role, required, preferred = ROLES[(i - 1) % len(ROLES)]
    tr = (i // 8 + i) % 2
    content = (
        f"Gereken beceriler: {required}. Tercihen {preferred}. "
        if tr
        else f"Required: {required}. Preferred: {preferred}. "
    )
    if i % 9 == 0:
        content = ""
    sentence = (
        "Ürün ekibiyle sürümleri denetler. " if tr else "Review service changes with the team. "
    )
    content += sentence * random.Random(SEED + i).randint(1, 4)
    return normalize_jobicy(
        {
            "id": i,
            "jobTitle": role,
            "companyName": f"Demo {i}",
            "jobGeo": "Anywhere",
            "jobType": ["Contract" if i % 4 == 0 else "Full-Time"],
            "pubDate": (NOW - timedelta(days=i % 14)).isoformat(),
            "jobDescription": content + suffix,
            "url": f"https://jobicy.com/jobs/{i}-synthetic",
        },
        TURKEY_TECH[0],
        observed,
        SourceState.DEMO,
        5000,
    )


def candidate(i):
    from careermatch.planning import SearchPreferences
    from careermatch.schemas import SearchFilters
    from careermatch.services import CandidateService, RecommendationOptions
    from scripts.recommendation_demo import resume

    lang = "tr" if i % 2 else "en"
    text = (
        "Python ve SQL ile servis geliştirdim."
        if lang == "tr"
        else "Built services with Python and SQL."
    )
    analysis = CandidateService().analyze_resume(*resume(lang, f"BenchPersona{i:04d} {text}"), lang)
    assert analysis.profile is not None
    role = (
        ("DevOps Engineer", "QA Automation Engineer")[i % 8 - 6] if i % 8 >= 6 else ROLES[i % 8][0]
    )
    prefs = SearchPreferences(
        selected_roles=(role,),
        accepted_detected_skills=(("SQL" if i % 2 else "Python"),),
        query_language=lang,
        filters=SearchFilters(country="Türkiye" if i % 2 else None),
    )
    return analysis.profile, prefs, RecommendationOptions(top_k=10, language=lang)


def disk(db):
    with db.connection() as conn:
        vectors, payload = conn.execute(
            "SELECT count(*),sum(length(vector)) FROM embeddings"
        ).fetchone()
        jobs = conn.execute("SELECT count(*) FROM jobs").fetchone()[0]
    return {
        "jobs": jobs,
        "vectors": vectors,
        "payload": payload or 0,
        **{
            name: p.stat().st_size if p.exists() else 0
            for name, p in ((s or "db", Path(str(db.path) + s)) for s in ("", "-wal", "-shm"))
        },
    }


def result_rows(result):
    return [row.model_dump(mode="json") for row in result.recommendations]


def measure(service, inputs, scenario):
    from careermatch.matching.embeddings.config import MODEL_REVISION
    from careermatch.services.resources import BASELINE_ID, CORPUS_ID

    start = time.perf_counter()
    cpu = time.process_time()
    result = service.recommend(*inputs)
    elapsed = time.perf_counter() - start
    row = {
        "scenario": scenario,
        "wall": elapsed,
        "cpu": time.process_time() - cpu,
        "language": inputs[2].language,
        "status": result.status,
        **memory(),
        **result.pool.model_dump(),
        "returned": len(result.recommendations),
        "stages": result.seconds,
        "counts": result.counts,
        "cache": asdict(result.cache),
        "ids": result.model_ids,
    }
    row["ranked"] = int(row["stages"].pop("observed_ranked_count", 0))
    if (
        result.status != "success"
        or result.model_ids["matching_profile"] != "legacy"
        or result.model_ids["revision"] != MODEL_REVISION
        or result.model_ids["tfidf"] != BASELINE_ID
        or result.model_ids["corpus"] != CORPUS_ID
        or result.sync.attempts
    ):
        raise ValueError(f"{scenario}: {result.status} {result.warnings}")
    return row, result


def exercise(size, case, db_path, real, data, checkpoint):
    from check_recommendations import equivalent

    from careermatch.matching.hybrid import HybridRanker
    from careermatch.providers.jobicy.models import StatusEntry
    from careermatch.services import ModelResources, RecommendationService
    from careermatch.storage.database import Database, StorageConfig
    from careermatch.storage.repository import JobRepository
    from careermatch.ui.resources import current_snapshot
    from careermatch.ui.session import Workflow
    from scripts.benchmark_storage import SyntheticBackend

    clock = [NOW]
    repo = JobRepository(Database(StorageConfig(path=db_path, mode="demo")), now=lambda: clock[0])

    def service():
        return RecommendationService(
            repo, resources=ModelResources(repo, demo_backend=None if real else SyntheticBackend())
        )

    def timed(name, call):
        start = time.perf_counter()
        value = call()
        data["setup"][name] = time.perf_counter() - start
        return value

    rows = data["requests"]

    def request(svc, inputs, name):
        row, res = measure(svc, inputs, name)
        rows.append(row)
        if (
            name in ("cold", "entire_cached", "reset", "inserted")
            or name == "sequence"
            and len(rows) % 10 == 0
        ):
            checkpoint()
        return res

    with ExitStack() as resources:
        original_assess = HybridRanker.assess

        def counted(ranker, *args, **kwargs):
            evidence, assessments = original_assess(ranker, *args, **kwargs)
            kwargs["timings"]["observed_ranked_count"] = len(assessments)
            return evidence, assessments

        resources.enter_context(patch.object(HybridRanker, "assess", counted))
        svc = service()
        resources.callback(svc.close)
        timed("schema", svc.initialize_storage)
        if case != "restart":
            jobs = [listing(i) for i in range(1, size + 1)]
            timed("insert", lambda: repo.upsert(jobs))
            timed("unchanged", lambda: repo.upsert(jobs))
            active = [
                StatusEntry(id=i, status="active", checked_at=NOW) for i in range(1, size + 1)
            ]
            timed("observe", lambda: repo.observe(active))
        data["disk_before"] = disk(repo.db)
        inp = candidate(0)
        first = request(svc, inp, "restart" if case == "restart" else "cold")
        assert first.model_ids["backend"] == ("local_e5" if real else "demo")
        assert first.pool.selected == min(size, 500) and len(first.recommendations) == min(10, size)
        assert first.cache.hits == (size if case == "restart" else 0)
        assert first.pool.omitted == max(size - 500, 0)

        def same(a, b):
            assert a.pool == b.pool and a.model_ids == b.model_ids
            assert equivalent(result_rows(a), result_rows(b))

        same(first, request(svc, inp, "warmup"))
        repeats = 20 if case == "study" else 3
        for _ in range(repeats):
            same(first, request(svc, inp, "warm"))
        flow = Workflow(result=first)
        data["freshness"] = []
        for _ in range(20):
            start = time.perf_counter()
            cpu = time.process_time()
            assert current_snapshot(flow, svc)
            data["freshness"].append(
                {"wall": time.perf_counter() - start, "cpu": time.process_time() - cpu}
            )
        data["disk_cached"] = disk(repo.db)
        if case == "study":
            wide = (*inp[:2], inp[2].model_copy(update={"top_k": size}))
            entire = request(svc, wide, "entire_cached")
            original = svc.resources.cache.lookup

            def misses(*args, **kwargs):
                _, expected, invalid = original(*args, **kwargs)
                return {}, expected, invalid

            for _ in range(3):
                with (
                    patch.object(svc.resources.cache, "lookup", misses),
                    patch.object(svc.resources.cache, "_save", return_value=0),
                ):
                    same(first, request(svc, inp, "recompute"))
                    same(entire, request(svc, wide, "entire_recompute"))
            people = [candidate(i) for i in range(30)]
            expected = []
            for person in people:
                res = request(svc, person, "sequence")
                assert res.cache.hits == size and res.counts["candidate_encodings"] == 1
                assert res.plan.filters.country == person[1].filters.country
                rows[-1]["disk"] = disk(repo.db)
                expected.append(res)
            assert disk(repo.db)["vectors"] == size
            data["waves"] = []
            for level, separate in ((1, False), (2, False), (4, False), (2, True)):
                services = [svc] * level
                if separate:
                    second = RecommendationService(repo, resources=svc.resources)
                    resources.callback(second.close)
                    services = [svc, second]
                barrier = threading.Barrier(level)

                def one(i, barrier=barrier, services=services):
                    barrier.wait(timeout=20)
                    row, res = measure(services[i], people[i], "concurrent")
                    same(expected[i], res)
                    return row

                worker_times = []

                def metered(submit, worker_times=worker_times):
                    def dispatch(fn, *args, **kwargs):
                        queued = time.perf_counter()

                        def execute():
                            entered = time.perf_counter()
                            try:
                                return fn(*args, **kwargs)
                            finally:
                                worker_times.append(
                                    {
                                        "queue": entered - queued,
                                        "execute": time.perf_counter() - entered,
                                    }
                                )

                        return submit(execute)

                    return dispatch

                with ExitStack() as wave:
                    for instance in set(services):
                        wave.enter_context(
                            patch.object(instance.worker, "submit", metered(instance.worker.submit))
                        )
                    executor = wave.enter_context(ThreadPoolExecutor(level))
                    start = time.perf_counter()
                    group = list(executor.map(one, range(level)))
                    total = time.perf_counter() - start
                data["waves"].append(
                    {
                        "clients": level,
                        "separate": separate,
                        "wall": total,
                        "rps": level / total,
                        "requests": group,
                        "worker_times": worker_times,
                    }
                )
                checkpoint()
        if case == "cache":
            with repo.db.transaction() as conn:
                conn.execute(
                    "DELETE FROM embeddings WHERE job IN (SELECT job FROM embeddings LIMIT 5)"
                )
            same(first, request(svc, inp, "partial"))
            with repo.db.transaction() as conn:
                conn.execute(
                    "UPDATE embeddings SET vector=zeroblob(1536) "
                    "WHERE rowid=(SELECT min(rowid) FROM embeddings)"
                )
            same(first, request(svc, inp, "invalid_vector"))
            assert rows[-1]["cache"]["invalid"] == 1
            clock[0] += timedelta(seconds=1)
            revised = listing(1, " Additional synthetic projects.", observed=clock[0])
            assert repo.upsert([revised]) == {"updated": 1}
            request(svc, inp, "changed_passage")
            assert rows[-1]["cache"]["misses"] == 1
            repo.upsert([listing(size + 1)])
            repo.observe([StatusEntry(id=size + 1, status="active", checked_at=NOW)])
            inserted = request(svc, inp, "inserted")
            assert rows[-1]["cache"]["misses"] == 1
            data["before_reset"] = memory()
            timed("reset", svc.resources.reset)
            data["after_reset"] = memory()
            checkpoint()
            same(inserted, request(svc, inp, "reset"))
        with repo.db.connection() as conn:
            data["integrity"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
            assert not conn.execute("PRAGMA foreign_key_check").fetchall()
            assert not conn.execute(
                "SELECT 1 FROM embeddings LEFT JOIN jobs ON jobs.id=embeddings.job "
                "WHERE jobs.id IS NULL"
            ).fetchall()
            assert all("BenchPersona" not in line for line in conn.iterdump())
            data["indexes"] = [
                r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")
            ]
        assert data["integrity"] == "ok"
        data["disk_end"] = disk(repo.db)
        data["warm_summary"] = stats([r["wall"] for r in rows if r["scenario"] == "warm"])


def worker(size, case, db_path, real, result_file):
    data = {"size": size, "case": case, "real_e5": real, "requests": [], "setup": {}}
    try:

        def checkpoint():
            result_file.with_suffix(".partial.json").write_text(json.dumps(data), encoding="utf-8")

        exercise(size, case, db_path, real, data, checkpoint)
    except Exception as err:
        data["error"] = type(err).__name__ + ": " + str(err)
        raise
    finally:
        result_file.write_text(json.dumps(data, ensure_ascii=True), encoding="utf-8")


def run(full, study_only=False):
    out = OUT / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8])
    out.mkdir(parents=True, exist_ok=False)
    print(out.relative_to(ROOT), flush=True)
    for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
        os.environ[k] = "1"
    environment = {
        "os": platform.platform(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "logical_cores": os.cpu_count(),
        "free_disk": shutil.disk_usage(out).free,
        "versions": {
            d.metadata["Name"]: d.version
            for d in importlib.metadata.distributions()
            if d.metadata["Name"]
        },
    }
    (out / "environment.json").write_text(json.dumps(environment, indent=2), encoding="utf-8")
    cases = [(s, "scale") for s in SIZES] if full else [(3, "smoke")]
    if full:
        cases += [(20, "cold2"), (20, "restart"), (20, "study"), (20, "cache")]
    if study_only:
        cases = [(20, "study"), (20, "cache")]
    config = {
        "cases": cases,
        "seed": SEED,
        "private_limit": 3 * 1024**3,
        "timeout": 480,
        "warmup": 1,
        "top_k": 10,
        "threads": 4,
        "batch": 16,
        "real_e5": full,
    }
    (out / "benchmark_config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        for size, case in cases:
            key = f"{size}-{case}"
            target = out / (key + ".json")
            db = Path(tmp) / (("20-cold2" if case == "restart" else key) + ".sqlite3")
            process = multiprocessing.get_context("spawn").Process(
                target=worker, args=(size, case, db, full, target)
            )
            start = time.perf_counter()
            process.start()
            reason = None
            while process.is_alive():
                private = memory(process.pid).get("private", 0)
                if (
                    time.perf_counter() - start > config["timeout"]
                    or private > config["private_limit"]
                ):
                    elapsed = time.perf_counter() - start
                    reason = f"Budget reached at {private} private bytes and {elapsed:.2f} seconds"
                    process.kill()
                    break
                process.join(0.2)
            process.join()
            code = process.exitcode
            process.close()
            if code:
                failed.append(key)
                if not target.exists():
                    target.write_text(
                        json.dumps({"error": reason or f"exit {code}"}), encoding="utf-8"
                    )
            print(
                key,
                "exit",
                code,
                "process seconds",
                round(time.perf_counter() - start, 3),
                flush=True,
            )
    return int(bool(failed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke", action="store_true")
    mode.add_argument("--full", action="store_true")
    mode.add_argument("--study", action="store_true")
    args = parser.parse_args()
    sys.exit(run(args.full or args.study, args.study))
