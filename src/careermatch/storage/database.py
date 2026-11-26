import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from careermatch.contracts.base import ContractModel
from careermatch.providers.jobicy.config import STATUS_BATCH_SIZE

ROOT = Path(__file__).resolve().parents[3]


class StorageError(ValueError):
    pass


class StorageConfig(ContractModel):
    path: Path = Path("data/local/careermatch.sqlite3")
    mode: Literal["live", "demo"] = "live"
    timeout_seconds: float = Field(default=5, strict=True, gt=0, le=30)
    busy_timeout_ms: int = Field(default=5000, strict=True, gt=0, le=30000)
    target_seconds: int = Field(default=14400, strict=True, ge=3600, le=31536000)
    minimum_seconds: int = Field(default=3600, strict=True, ge=3600, le=31536000)
    active_ttl_seconds: int = Field(default=21600, strict=True, gt=0, le=604800)
    max_status_batches: int = Field(default=3, strict=True, ge=1, le=5)
    job_days: int = Field(default=30, strict=True, ge=0, le=3650)
    history_days: int = Field(default=30, strict=True, ge=0, le=3650)
    sync_days: int = Field(default=30, strict=True, ge=0, le=3650)
    max_jobs: int = Field(default=10000, strict=True, ge=1, le=100000)
    max_embeddings: int = Field(default=10000, strict=True, ge=1, le=100000)
    dimension: Literal[384] = 384

    @property
    def status_id_limit(self) -> int:
        return self.max_status_batches * STATUS_BATCH_SIZE

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (
            self.target_seconds < self.minimum_seconds
            or self.path.suffix != ".sqlite3"
            or self.path.as_posix().startswith("//")
            or ":/" in self.path.as_posix().removeprefix(self.path.drive)
        ):
            raise StorageError("Invalid local storage settings.")
        return self


def load_config(path: Path = ROOT / "configs/storage.json") -> StorageConfig:
    with path.open("rb") as stream:
        data = stream.read(16385)
    if len(data) > 16384:
        raise StorageError("Storage configuration exceeds size limit.")
    return StorageConfig.model_validate_json(data)


def stamp(value: datetime) -> str:
    if value.utcoffset() is None:
        raise StorageError("Timezone required.")
    return value.astimezone(UTC).isoformat(timespec="microseconds")


DDL = """
CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY, applied TEXT NOT NULL,
    mode TEXT NOT NULL CHECK(mode IN ('live','demo')));
CREATE TABLE revoked(provider TEXT PRIMARY KEY);
CREATE TABLE jobs(id TEXT PRIMARY KEY, provider TEXT NOT NULL, payload TEXT NOT NULL
    CHECK(length(payload)<=1048576), record_hash TEXT NOT NULL, input_hash TEXT,
    first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, published TEXT,
    status TEXT CHECK(status IN ('active','closed','unknown')), checked TEXT, attempted TEXT,
    attempt_outcome TEXT, observed TEXT);
CREATE INDEX jobs_published ON jobs(published DESC,id);
CREATE INDEX jobs_checked ON jobs(status,checked);
CREATE INDEX jobs_seen ON jobs(last_seen,id);
CREATE INDEX jobs_attempted ON jobs(coalesce(attempted,first_seen),
    attempted IS NOT NULL,first_seen,id);
CREATE TABLE provenance(job TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    geo TEXT NOT NULL, industry TEXT NOT NULL, page_size INTEGER NOT NULL,
    first_seen TEXT NOT NULL,last_seen TEXT NOT NULL, PRIMARY KEY(job,geo,industry,page_size));
CREATE TABLE status_history(job TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    status TEXT,checked TEXT,observed TEXT NOT NULL,outcome TEXT NOT NULL);
CREATE UNIQUE INDEX history_unique ON status_history(job,ifnull(checked,observed),
    ifnull(status,''),outcome);
CREATE INDEX history_observed ON status_history(observed);
CREATE TABLE sync_runs(owner TEXT PRIMARY KEY,provider TEXT NOT NULL,started TEXT NOT NULL,
    finished TEXT,outcome TEXT NOT NULL,scope TEXT NOT NULL,summary TEXT NOT NULL DEFAULT '{}');
CREATE INDEX sync_started ON sync_runs(started DESC);
CREATE TABLE sync_state(provider TEXT PRIMARY KEY,owner TEXT,expires TEXT,attempted TEXT NOT NULL,
    successful TEXT,next_allowed TEXT NOT NULL);
CREATE TABLE embeddings(job TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    input_hash TEXT NOT NULL,model TEXT NOT NULL,dimension INTEGER NOT NULL,dtype TEXT NOT NULL,
    chunks INTEGER NOT NULL,vector BLOB NOT NULL CHECK(length(vector)<=1536),
    checksum TEXT NOT NULL,created TEXT NOT NULL,accessed TEXT NOT NULL,
    PRIMARY KEY(job,input_hash,model));
CREATE INDEX embedding_access ON embeddings(accessed,job);
"""


MIGRATIONS = (DDL,)
SCHEMA = len(MIGRATIONS)


class Database:
    def __init__(self, config: StorageConfig):
        self.config = StorageConfig.model_validate(config)
        self.path = (ROOT / self.config.path).resolve()

    @contextmanager
    def connection(self, *, initialize: bool = False) -> Iterator[sqlite3.Connection]:
        uri = self.path.as_uri() + ("?mode=rwc" if initialize else "?mode=rw")
        try:
            with closing(
                sqlite3.connect(
                    uri, timeout=self.config.timeout_seconds, uri=True, isolation_level=None
                )
            ) as conn:
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute(f"PRAGMA busy_timeout={self.config.busy_timeout_ms}")
                if not initialize:
                    self.verify(conn)
                yield conn
        except sqlite3.Error as exc:
            code = getattr(exc, "sqlite_errorname", "SQLITE_ERROR")
            raise StorageError(f"SQLite operation failed ({code}).") from None

    def verify(self, conn: sqlite3.Connection) -> None:
        if self._version(conn) != SCHEMA:
            raise StorageError("Database requires an explicit schema migration.")

    def _version(self, conn: sqlite3.Connection) -> int:
        history = conn.execute(
            "SELECT version,mode FROM schema_migrations ORDER BY version"
        ).fetchall()
        if (
            not history
            or len(history) > SCHEMA
            or any(
                tuple(row) != (version, self.config.mode) for version, row in enumerate(history, 1)
            )
        ):
            raise StorageError("Unsupported schema history or storage mode.")
        return len(history)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.connection() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            yield conn

    def initialize(self) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.connection(initialize=True) as conn, conn:
            if conn.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                raise StorageError("Local file-backed database requires WAL.")
            conn.execute("BEGIN IMMEDIATE")
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            current = self._version(conn) if tables else 0
            for version, script in enumerate(MIGRATIONS[current:], current + 1):
                for statement in script.split(";"):
                    if statement.strip():
                        conn.execute(statement)
                conn.execute(
                    "INSERT INTO schema_migrations VALUES(?,?,?)",
                    (version, stamp(datetime.now(UTC)), self.config.mode),
                )

    def integrity(self) -> bool:
        with self.connection() as conn:
            return (
                conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                and not conn.execute("PRAGMA foreign_key_check").fetchone()
            )


def canonical_json(value: object) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
