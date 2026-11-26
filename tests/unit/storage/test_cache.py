import hashlib
from datetime import timedelta

import numpy as np
import pytest

from careermatch.matching.embeddings import EmbeddingConfig, SemanticEncoder
from careermatch.providers.jobicy.models import StatusEntry
from careermatch.storage.database import Database, StorageConfig, StorageError
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.maintenance import cleanup
from careermatch.storage.repository import JobRepository


@pytest.mark.parametrize(
    "damage", ["dimension", "length", "nan", "inf", "norm", "checksum", "dtype", "chunks"]
)
def test_invalid_vectors_recomputed(storage_repo, storage_listing, semantic_backend, damage):
    repo = storage_repo
    job = storage_listing()
    repo.upsert([job])
    cache = SQLiteJobCache(repo)
    encoder = SemanticEncoder(backend=semantic_backend, batch_cache=cache)
    original = encoder.encode_jobs([job.job])[0]
    with repo.db.transaction() as c:
        if damage in ("nan", "inf", "norm", "length"):
            v = original.vector.copy()
            v[0] = {"nan": np.nan, "inf": np.inf, "norm": 3, "length": 0}[damage]
            blob = v.astype("<f4").tobytes() if damage != "length" else b"a"
            c.execute(
                "UPDATE embeddings SET vector=?,checksum=?",
                (blob, hashlib.sha256(blob).hexdigest()),
            )
        else:
            sql = {
                "dimension": "UPDATE embeddings SET dimension=2",
                "dtype": "UPDATE embeddings SET dtype='float64'",
                "chunks": "UPDATE embeddings SET chunks=300",
                "checksum": "UPDATE embeddings SET checksum='bad'",
            }
            c.execute(sql[damage])
    assert cache.inspect() == {"entries": 1, "invalid": 1}
    result = encoder.encode_jobs([job.job])[0]
    assert cache.metrics.invalid == 1 and cache.metrics.recomputed == 1
    assert np.array_equal(original.vector, result.vector)
    assert cache.inspect()["invalid"] == 0


def test_content_config_isolation_and_cache_race(
    storage_repo, storage_clock, storage_listing, semantic_backend, monkeypatch
):
    repo = storage_repo
    rows = [storage_listing(2, jobDescription="Systems research"), storage_listing(1)]
    repo.upsert(rows)
    cache = SQLiteJobCache(repo)
    encoder = SemanticEncoder(backend=semantic_backend, batch_cache=cache)
    docs = encoder.encode_jobs([row.job for row in rows])
    reversed_docs = encoder.encode_jobs([row.job for row in reversed(rows)])
    assert np.array_equal(docs[1].vector, reversed_docs[0].vector)
    assert cache.metrics.hits == 2 and cache.metrics.misses == 0
    storage_clock[0] += timedelta(minutes=1)
    salary = storage_listing(salaryMin=100)
    repo.upsert([salary])
    encoder.encode_jobs([salary.job])
    assert cache.metrics.hits == 1
    other = SemanticEncoder(
        EmbeddingConfig(chunk_token_limit=380), backend=semantic_backend, batch_cache=cache
    )
    other.encode_jobs([salary.job])
    assert cache.metrics.misses == 1 and other.model_id != encoder.model_id
    assert cache.lookup([salary.job], "a" * 64)[0] == {}
    storage_clock[0] += timedelta(minutes=1)
    updated = storage_listing(jobTitle="Systems Analyst")
    repo.upsert([updated])
    assert cache.inspect()["entries"] == 1
    encoder.encode_jobs([rows[0].job, updated.job])
    assert cache.metrics.hits == 1 and cache.metrics.recomputed == 1
    storage_clock[0] += timedelta(minutes=1)
    race = storage_listing(jobDescription="Database reliability")
    repo.upsert([race])
    function = semantic_backend.encode

    def change(texts, *, batch_size):
        storage_clock[0] += timedelta(minutes=1)
        repo.upsert([storage_listing(jobDescription="Newer text")])
        return function(texts, batch_size=batch_size)

    monkeypatch.setattr(semantic_backend, "encode", change)
    with pytest.raises(StorageError, match="changed"):
        encoder.encode_jobs([race.job])
    assert cache.inspect()["entries"] == 1


def test_cache_removal_and_namespace(
    storage_repo, storage_listing, storage_clock, semantic_backend, tmp_path
):
    repo = storage_repo
    row = storage_listing()
    repo.upsert([row])
    cache = SQLiteJobCache(repo)
    encoder = SemanticEncoder(backend=semantic_backend, batch_cache=cache)
    encoder.encode_jobs([row.job])
    repo.observe([StatusEntry(id=1, status="closed", checked_at=storage_clock[0])])
    assert cache.inspect()["entries"] == 0
    with pytest.raises(StorageError):
        encoder.encode_jobs([row.job])
    storage_clock[0] += timedelta(seconds=1)
    repo.observe([StatusEntry(id=1, status="active", checked_at=storage_clock[0])])
    encoder.encode_jobs([row.job])
    storage_clock[0] += timedelta(days=31)
    assert cleanup(repo)["embeddings"] == 1
    assert repo.revoke_and_purge("jobicy") == 1 and cache.inspect()["entries"] == 0
    with pytest.raises(StorageError):
        encoder.encode_jobs([row.job])
    live = Database(StorageConfig(path=tmp_path / "live.sqlite3"))
    live.initialize()
    encoder.batch_cache = SQLiteJobCache(JobRepository(live))
    with pytest.raises(StorageError, match="verified local E5"):
        encoder.encode_jobs([row.job])


def test_capacity_and_model_revision_isolation(storage_repo, storage_listing, semantic_backend):
    config = StorageConfig(path=storage_repo.db.path, mode="demo", max_embeddings=1)
    repo = JobRepository(Database(config), now=storage_repo.now)
    rows = [storage_listing(1), storage_listing(2)]
    repo.upsert(rows)
    cache = SQLiteJobCache(repo)
    encoder = SemanticEncoder(backend=semantic_backend, batch_cache=cache)
    encoder.encode_jobs([r.job for r in rows])
    assert cache.inspect() == {"entries": 1, "invalid": 0}
    revision = "b" * 40
    semantic_backend.model_revision = revision
    encoder = SemanticEncoder(
        EmbeddingConfig(model_revision=revision), backend=semantic_backend, batch_cache=cache
    )
    encoder.encode_jobs([rows[1].job])
    assert cache.metrics.misses == 1 and cache.inspect()["entries"] == 1
