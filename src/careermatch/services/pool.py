from collections import Counter
from dataclasses import dataclass
from heapq import heappush, heapreplace
from time import perf_counter

from careermatch.contracts.titles import SeniorityCompatibility, SeniorityEvidence
from careermatch.planning.title_evidence import interpret_seniority
from careermatch.providers.jobicy.models import GeographyAssessment
from careermatch.providers.selection import FilterOutcome
from careermatch.providers.service import assess_listing
from careermatch.schemas import SearchFilters
from careermatch.services.models import PoolSummary
from careermatch.storage.database import canonical_json
from careermatch.storage.repository import JobRepository, StoredJob, digest


@dataclass(frozen=True, repr=False)
class Entry:
    stored: StoredJob
    geography: GeographyAssessment | None
    seniority: SeniorityEvidence
    seniority_compatibility: SeniorityCompatibility

    @property
    def identity(self) -> str:
        return self.stored.listing.job.identity

    @property
    def version(self) -> tuple[str, str, str | None]:
        return self.identity, self.stored.record_hash, self.stored.input_hash


@dataclass(frozen=True, repr=False)
class Pool:
    entries: tuple[Entry, ...]
    summary: PoolSummary

    @property
    def versions(self):
        return tuple(entry.version for entry in self.entries)


def seniority_compatibility(
    evidence: SeniorityEvidence, filters: SearchFilters
) -> SeniorityCompatibility | None:
    choices = filters.seniority_levels
    if not choices:
        return "unrestricted"
    if evidence.status == "conflicting":
        return None
    if evidence.status == "unknown":
        return "unknown_included" if "unknown" in choices else None
    return "matched" if evidence.level in choices else None


def read_pool(repo: JobRepository, filters: SearchFilters, budget: int, times: dict) -> Pool:
    counts = Counter()
    heap = []
    start = perf_counter()
    filter_seconds = 0.0
    with repo.fresh_snapshot() as (now, counts["stored"], rows):
        for stored in rows:
            if stored is None:
                counts["invalid"] += 1
                continue
            counts["fresh_active"] += 1
            step = perf_counter()
            outcome, geo = assess_listing(stored.listing, filters, now)
            if geo:
                counts[geo.status] += 1
            if outcome != FilterOutcome.MATCH:
                if not geo or geo.status == "compatible":
                    counts["filter_" + outcome.value] += 1
                filter_seconds += perf_counter() - step
                continue
            job = stored.listing.job
            seniority = interpret_seniority(
                job.title, stored.listing.metadata.seniority, job.employment_type
            )
            if seniority.status != "known":
                counts["seniority_" + seniority.status] += 1
            compatibility = seniority_compatibility(seniority, filters)
            if compatibility is None:
                counts["seniority_excluded"] += 1
            else:
                counts["eligible"] += 1
                entry = Entry(stored, geo, seniority, compatibility)
                item = (-int(digest(entry.identity), 16), entry.identity, entry)
                if len(heap) < budget:
                    heappush(heap, item)
                elif item[:2] > heap[0][:2]:
                    heapreplace(heap, item)
            filter_seconds += perf_counter() - step
    times["filter_and_select"] = filter_seconds
    times["repository_read"] = perf_counter() - start - filter_seconds
    counts["selected"] = len(heap)
    counts["omitted"] = counts["eligible"] - len(heap)
    entries = tuple(item[2] for item in sorted(heap, key=lambda x: x[1]))
    fingerprint = digest(canonical_json([entry.version for entry in entries]))
    return Pool(entries, PoolSummary(**counts, selected_fingerprint=fingerprint))
