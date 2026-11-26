import hashlib
import re
import sqlite3
from collections.abc import Sequence
from contextvars import ContextVar
from dataclasses import dataclass
from time import perf_counter

import numpy as np

from careermatch.matching.embeddings.cache import EncodedDocument
from careermatch.matching.embeddings.encoder import SemanticEncoder
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.schemas import CanonicalJob
from careermatch.storage.database import StorageError, canonical_json, stamp
from careermatch.storage.repository import VISIBLE, JobRepository, bounded, passage_hash


@dataclass
class CacheMetrics:
    requested: int = 0
    hits: int = 0
    misses: int = 0
    invalid: int = 0
    recomputed: int = 0
    stored: int = 0
    encoder_calls: int = 0
    lookup_seconds: float = 0.0
    encoding_seconds: float = 0.0
    persistence_seconds: float = 0.0


def decode(row: sqlite3.Row) -> EncodedDocument | None:
    blob = row["vector"]
    if (
        row["dimension"] != 384
        or row["dtype"] != "<f4"
        or not isinstance(blob, bytes)
        or len(blob) != 1536
        or type(row["chunks"]) is not int
        or not 1 <= row["chunks"] <= 256
        or hashlib.sha256(blob).hexdigest() != row["checksum"]
    ):
        return None
    vector = np.frombuffer(blob, dtype="<f4")
    if not np.isfinite(vector).all() or not np.isclose(
        np.linalg.norm(vector), 1, rtol=0, atol=1e-5
    ):
        return None
    return EncodedDocument(vector, row["chunks"])


class SQLiteJobCache:
    def __init__(self, repo: JobRepository):
        self.repo = repo
        self._metrics = ContextVar("job_cache_metrics", default=None)

    @property
    def metrics(self) -> CacheMetrics | None:
        return self._metrics.get()

    def lookup(
        self,
        jobs: Sequence[CanonicalJob],
        model_id: str,
        *,
        limit: int = 100000,
        max_chunks: int = 256,
    ) -> tuple[dict[str, EncodedDocument], dict[str, str], int]:
        if not re.fullmatch(r"[a-f0-9]{64}", model_id):
            raise StorageError("Invalid encoder fingerprint.")
        if jobs:
            bounded(len(jobs))
        if any(
            not isinstance(job, CanonicalJob) or job.source_state != self.repo.db.config.mode
            for job in jobs
        ):
            raise StorageError("Job provenance does not match this database.")
        expected = {job.identity: passage_hash(job, limit) for job in jobs}
        if len(expected) != len(jobs):
            raise StorageError("Duplicate job identities.")
        with self.repo.db.transaction() as conn:
            if not all(
                self.repo.allowed(conn, "jobicy", action)
                for action in ("process", "persist", "embeddings")
            ):
                raise StorageError("Embedding persistence permission denied.")
            rows = conn.execute(
                """SELECT j.id,j.input_hash AS current_hash,j.status,e.*
                FROM json_each(?) AS requested JOIN jobs j ON j.id=requested.value
                LEFT JOIN embeddings e ON e.job=j.id AND e.input_hash=j.input_hash AND e.model=?
                WHERE """
                + VISIBLE,
                (canonical_json(list(expected)), model_id),
            )
            found, valid, invalid = set(), {}, []
            for row in rows:
                identity = row["id"]
                if row["status"] == "closed" or row["current_hash"] != expected[identity]:
                    raise StorageError("Job closed or embedding input changed.")
                found.add(identity)
                if row["model"] is None:
                    continue
                document = decode(row)
                if document is None or document.chunk_count > max_chunks:
                    invalid.append((identity, expected[identity], model_id))
                else:
                    valid[identity] = document
            if found != expected.keys():
                raise StorageError("Batch requires permitted stored jobs.")
            conn.executemany(
                "DELETE FROM embeddings WHERE job=? AND input_hash=? AND model=?", invalid
            )
            now = stamp(self.repo.now())
            conn.executemany(
                "UPDATE embeddings SET accessed=? WHERE job=? AND input_hash=? AND model=?",
                [(now, key, expected[key], model_id) for key in valid],
            )
        return valid, expected, len(invalid)

    def _save(
        self,
        jobs: tuple[CanonicalJob, ...],
        documents: tuple[EncodedDocument, ...],
        expected: dict[str, str],
        model: str,
    ) -> int:
        now = stamp(self.repo.now())
        with self.repo.db.transaction() as conn:
            if not all(
                self.repo.allowed(conn, "jobicy", action)
                for action in ("process", "persist", "embeddings")
            ):
                raise StorageError("Embedding permission revoked.")
            for job, doc in zip(jobs, documents, strict=True):
                vector = doc.vector
                if (
                    vector.shape != (384,)
                    or vector.dtype != np.float32
                    or not np.isfinite(vector).all()
                    or not np.isclose(np.linalg.norm(vector), 1, rtol=0, atol=1e-5)
                ):
                    raise StorageError("Invalid job embedding.")
                blob = vector.astype("<f4", copy=False).tobytes()
                written = conn.execute(
                    """INSERT OR REPLACE INTO embeddings
                    SELECT id,input_hash,?,384,'<f4',?,?,?,?,? FROM jobs
                    WHERE id=? AND input_hash=? AND status IS NOT 'closed' AND """
                    + VISIBLE,
                    (
                        model,
                        doc.chunk_count,
                        blob,
                        hashlib.sha256(blob).hexdigest(),
                        now,
                        now,
                        job.identity,
                        expected[job.identity],
                    ),
                )
                if written.rowcount != 1:
                    raise StorageError("Job changed during encoding.")
            conn.execute(
                """DELETE FROM embeddings WHERE rowid IN (SELECT rowid FROM embeddings
                ORDER BY accessed,job,model LIMIT (SELECT max(0,count(*)-?) FROM embeddings))""",
                (self.repo.db.config.max_embeddings,),
            )
        return len(documents)

    def prepare(
        self, encoder: SemanticEncoder, jobs: tuple[CanonicalJob, ...]
    ) -> tuple[EncodedDocument, ...]:
        if self.repo.db.config.mode == "live" and not encoder.real_model:
            raise StorageError("Live storage requires the verified local E5 backend.")
        report = CacheMetrics(requested=len(jobs))
        self._metrics.set(report)
        start = perf_counter()
        valid, expected, report.invalid = self.lookup(
            jobs,
            encoder.model_id,
            limit=encoder.config.max_text_characters,
            max_chunks=encoder.config.max_chunks_per_document,
        )
        report.lookup_seconds = perf_counter() - start
        missing = tuple(job for job in jobs if job.identity not in valid)
        report.hits, report.misses = len(valid), len(missing)

        def count_batch() -> None:
            report.encoder_calls += 1

        if missing:
            start = perf_counter()
            computed = encoder._job_documents(missing, False, count_batch)
            report.encoding_seconds = perf_counter() - start
            report.recomputed = len(computed)
            valid.update((job.identity, doc) for job, doc in zip(missing, computed, strict=True))
        if (
            any(doc.chunk_count > encoder.config.max_chunks_per_document for doc in valid.values())
            or sum(doc.chunk_count for doc in valid.values()) > encoder.config.max_total_chunks
        ):
            raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
        if missing:
            start = perf_counter()
            report.stored = self._save(missing, computed, expected, encoder.model_id)
            report.persistence_seconds = perf_counter() - start
        return tuple(valid[job.identity] for job in jobs)

    def inspect(self) -> dict[str, int]:
        with self.repo.db.connection() as conn:
            rows = conn.execute("SELECT * FROM embeddings")
            count = invalid = 0
            for row in rows:
                count += 1
                invalid += decode(row) is None
            return {"entries": count, "invalid": invalid}
