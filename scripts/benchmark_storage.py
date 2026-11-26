import json
import platform
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.config import MODEL_REVISION
from careermatch.providers.jobicy.config import TURKEY_TECH
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.providers.jobicy.normalizer import normalize_jobicy
from careermatch.schemas import SourceState
from careermatch.storage.database import Database, StorageConfig
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.maintenance import cleanup
from careermatch.storage.repository import FRESH, ORDER, READ, VISIBLE, JobRepository


class SyntheticBackend:
    embedding_dimension = 384
    model_revision = MODEL_REVISION
    max_sequence_length = 512

    @staticmethod
    def tokenizer(text: str, **options) -> dict:
        offsets = [m.span() for m in re.finditer(r"\S+", text)]
        ids = list(range(len(offsets) + (2 if options.get("add_special_tokens", True) else 0)))
        return {"input_ids": ids, "offset_mapping": offsets}

    def encode(self, texts: list[str], *, batch_size: int) -> np.ndarray:
        vectors = np.zeros((len(texts), 384), dtype=np.float32)
        for index, text in enumerate(texts):
            vectors[index, len(text) % 384] = 1
        return vectors


def listing(
    identifier: int, now: datetime, description: str = "Build synthetic SQL reporting tools."
):
    return normalize_jobicy(
        {
            "id": identifier,
            "jobTitle": f"Example developer {identifier}",
            "url": f"https://jobicy.com/jobs/{identifier}-example",
            "jobDescription": description,
            "jobGeo": "Anywhere",
        },
        TURKEY_TECH[0],
        now,
        SourceState.DEMO,
        5000,
    )


def benchmark(size: int) -> dict:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    times = {}

    def measure(name, function):
        start = perf_counter()
        result = function()
        times[name] = perf_counter() - start
        return result

    with TemporaryDirectory() as directory:
        config = StorageConfig(path=Path(directory) / "benchmark.sqlite3", mode="demo")
        db = Database(config)
        db.initialize()
        repo = JobRepository(db, now=lambda: now)
        rows = [listing(i, now) for i in range(1, size + 1)]
        jobs = tuple(row.job for row in rows)
        inserted = measure("insert", lambda: repo.upsert(rows))
        repeated = measure("repeat", lambda: repo.upsert(rows))
        duplicate = measure("duplicate_pair", lambda: repo.upsert([rows[0], rows[0]]))
        measure("lookup", lambda: repo.get_job(jobs[-1].identity))
        state = [StatusEntry(id=i, status="active", checked_at=now) for i in range(1, size + 1)]
        measure("status", lambda: repo.observe(state))
        active = measure("fresh_active", lambda: repo.list_jobs(size, fresh_active=True))
        cache = SQLiteJobCache(repo)
        encoder = SemanticEncoder(backend=SyntheticBackend(), batch_cache=cache)
        encoder.encode_jobs(jobs)
        measure("batch_cache_lookup", lambda: encoder.encode_jobs(jobs))
        now += timedelta(seconds=1)
        measure("invalidate_one", lambda: repo.upsert([listing(1, now, "Revised synthetic work.")]))

        def reopen():
            return JobRepository(Database(config), now=lambda: now).get_job(jobs[-1].identity)

        measure("reopen_and_lookup", reopen)
        with db.connection() as conn:
            plans = {
                "identity": [
                    r[3]
                    for r in conn.execute(
                        "EXPLAIN QUERY PLAN " + READ + VISIBLE + " AND id=?", (jobs[-1].identity,)
                    )
                ],
                "freshness": [
                    r[3]
                    for r in conn.execute(
                        "EXPLAIN QUERY PLAN "
                        + READ
                        + VISIBLE
                        + " AND "
                        + FRESH
                        + ORDER
                        + " LIMIT ?",
                        (*repo.window(), size),
                    )
                ],
            }
        disk_bytes = db.path.stat().st_size
        now += timedelta(days=31)
        removed = measure("cleanup", lambda: cleanup(repo, dry_run=False, limit=size))
        if not (
            inserted == {"inserted": size}
            and repeated == {"unchanged": size}
            and duplicate == {"unchanged": 2}
            and len(active) == size
            and removed["jobs"] == size
            and cache.metrics.hits == size
            and removed["embeddings"] == size - 1
            and db.integrity()
        ):
            raise ValueError("Synthetic benchmark validation failed.")
        return {"size": size, "seconds": times, "bytes_before_cleanup": disk_bytes, "plans": plans}


if __name__ == "__main__":
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "cpu": platform.processor(),
                "results": [benchmark(size) for size in (100, 1000)],
            },
            indent=2,
        )
    )
