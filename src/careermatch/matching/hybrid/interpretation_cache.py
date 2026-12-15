import hashlib
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from threading import Lock
from time import perf_counter

from careermatch.contracts.titles import RoleEvidence, SeniorityEvidence
from careermatch.matching.hybrid.models import JobRequirements
from careermatch.schemas import CanonicalJob
from careermatch.storage.database import canonical_json

CACHE_VERSION = "job-interp-cache-v1"
DEFAULT_MAX_ENTRIES = 1024
DEFAULT_MAX_BYTES = 8 * 1024 * 1024
SAFE_INVALIDATION_REASONS = frozenset(
    {"permission_revoked", "resource_reset", "manual_clear"}
)


@dataclass
class InterpretationCacheMetrics:
    requested: int = 0
    hits: int = 0
    misses: int = 0
    interpreter_calls: int = 0
    insertions: int = 0
    evictions: int = 0
    invalidations: int = 0
    invalidation_reasons: tuple[str, ...] = ()
    lookup_seconds: float = 0.0
    interpretation_seconds: float = 0.0
    cache_version: str = CACHE_VERSION
    max_entries: int = DEFAULT_MAX_ENTRIES
    max_bytes: int = DEFAULT_MAX_BYTES


@dataclass(frozen=True)
class InterpretationCacheSnapshot:
    entries: int
    max_entries: int
    payload_bytes: int
    max_bytes: int
    total_evictions: int
    total_invalidations: int
    last_invalidation_reason: str | None
    cache_version: str
    sources_count: int


@dataclass(frozen=True, slots=True)
class CachedJobInterpretation:
    requirements: JobRequirements
    role_evidence: RoleEvidence
    seniority: SeniorityEvidence
    description_quality: str
    source: str
    source_state: str
    payload_bytes: int


def model_fingerprint(model: object) -> str:
    dumped = model.model_dump(mode="json")
    return hashlib.sha256(canonical_json(dumped).encode("utf-8")).hexdigest()


def estimate_payload_bytes(
    requirements: JobRequirements,
    role_evidence: RoleEvidence,
    seniority: SeniorityEvidence,
) -> int:
    return (
        len(requirements.model_dump_json().encode("utf-8"))
        + len(role_evidence.model_dump_json().encode("utf-8"))
        + len(seniority.model_dump_json().encode("utf-8"))
        + 256
    )


def job_cache_key(
    job: CanonicalJob,
    interpreter_id: Mapping[str, str],
    *,
    provider_seniority: str | None = None,
    cache_version: str = CACHE_VERSION,
) -> str:
    description_sha256 = hashlib.sha256(job.description.encode("utf-8")).hexdigest()
    payload = {
        "cache_version": cache_version,
        "interpreter": dict(sorted(interpreter_id.items())),
        "identity": job.identity,
        "source": job.source,
        "source_state": job.source_state,
        "title": job.title,
        "description_sha256": description_sha256,
        "description_quality": job.description_quality,
        "required_skills": list(job.required_skills),
        "preferred_skills": list(job.preferred_skills),
        "years_required": job.years_required,
        "employment_type": job.employment_type,
        "provider_seniority": provider_seniority,
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


class JobInterpretationCache:
    def __init__(
        self,
        *,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        max_bytes: int = DEFAULT_MAX_BYTES,
        cache_version: str = CACHE_VERSION,
    ) -> None:
        if type(max_entries) is not int or max_entries < 1:
            raise ValueError("Invalid cache entry capacity.")
        if type(max_bytes) is not int or max_bytes < 1024:
            raise ValueError("Invalid cache payload byte budget.")
        if not cache_version or not isinstance(cache_version, str):
            raise ValueError("Invalid cache version.")
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self.cache_version = cache_version
        self._lock = Lock()
        self._entries: OrderedDict[str, CachedJobInterpretation] = OrderedDict()
        self._payload_bytes = 0
        self._total_evictions = 0
        self._total_invalidations = 0
        self._last_invalidation_reason: str | None = None
        self._generation = 0

    def get_or_compute(
        self,
        key: str,
        *,
        source: str,
        source_state: str,
        description_quality: str,
        compute: Callable[[], tuple[JobRequirements, RoleEvidence, SeniorityEvidence]],
        metrics: InterpretationCacheMetrics | None = None,
    ) -> CachedJobInterpretation:
        if metrics is not None:
            metrics.requested += 1
        lookup_start = perf_counter()
        with self._lock:
            existing = self._entries.get(key)
            if existing is not None:
                self._entries.move_to_end(key)
                if metrics is not None:
                    metrics.hits += 1
                    metrics.lookup_seconds += perf_counter() - lookup_start
                return existing
            start_gen = self._generation
            if metrics is not None:
                metrics.misses += 1
                metrics.lookup_seconds += perf_counter() - lookup_start

        compute_start = perf_counter()
        try:
            if metrics is not None:
                metrics.interpreter_calls += 1
            requirements, role_evidence, seniority = compute()
        finally:
            if metrics is not None:
                metrics.interpretation_seconds += perf_counter() - compute_start

        payload_bytes = estimate_payload_bytes(requirements, role_evidence, seniority)
        entry = CachedJobInterpretation(
            requirements=requirements,
            role_evidence=role_evidence,
            seniority=seniority,
            description_quality=description_quality,
            source=source,
            source_state=source_state,
            payload_bytes=payload_bytes,
        )

        with self._lock:
            if self._generation == start_gen and payload_bytes <= self.max_bytes:
                previous = self._entries.get(key)
                if previous is not None:
                    self._payload_bytes -= previous.payload_bytes
                    self._entries[key] = entry
                    self._entries.move_to_end(key)
                    self._payload_bytes += payload_bytes
                else:
                    self._entries[key] = entry
                    self._payload_bytes += payload_bytes
                    if metrics is not None:
                        metrics.insertions += 1
                while (
                    len(self._entries) > self.max_entries
                    or self._payload_bytes > self.max_bytes
                ):
                    _, evicted = self._entries.popitem(last=False)
                    self._payload_bytes -= evicted.payload_bytes
                    self._total_evictions += 1
                    if metrics is not None:
                        metrics.evictions += 1
        return entry

    def invalidate_source(
        self, provider: str, *, reason: str = "permission_revoked"
    ) -> int:
        if reason not in SAFE_INVALIDATION_REASONS:
            raise ValueError("Unsupported cache invalidation reason.")
        with self._lock:
            self._generation += 1
            keys = [k for k, v in self._entries.items() if v.source == provider]
            for key in keys:
                removed = self._entries.pop(key)
                self._payload_bytes -= removed.payload_bytes
            count = len(keys)
            if count:
                self._total_invalidations += count
                self._last_invalidation_reason = reason
            return count

    def clear(self, *, reason: str = "resource_reset") -> int:
        if reason not in SAFE_INVALIDATION_REASONS:
            raise ValueError("Unsupported cache invalidation reason.")
        with self._lock:
            self._generation += 1
            count = len(self._entries)
            self._entries.clear()
            self._payload_bytes = 0
            if count:
                self._total_invalidations += count
                self._last_invalidation_reason = reason
            return count

    def providers(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted({entry.source for entry in self._entries.values()}))

    def snapshot(self) -> InterpretationCacheSnapshot:
        with self._lock:
            return InterpretationCacheSnapshot(
                entries=len(self._entries),
                max_entries=self.max_entries,
                payload_bytes=self._payload_bytes,
                max_bytes=self.max_bytes,
                total_evictions=self._total_evictions,
                total_invalidations=self._total_invalidations,
                last_invalidation_reason=self._last_invalidation_reason,
                cache_version=self.cache_version,
                sources_count=len({entry.source for entry in self._entries.values()}),
            )
