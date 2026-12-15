# Task 17-H — Bounded Job Interpretation Cache Validation (RW07)

## 1. RW07 motivation and root cause

Prior real-world diagnostics on 224 active Jobicy postings showed that job interpretation (`job_interpretation`) accounted for approximately 12.52 s median time (~77.2% of ~16.17 s warm recommendation requests) because unchanged job descriptions were re-interpreted on every request, even while job embeddings were served from persistent SQLite cache (`SQLiteJobCache`).

Code inspection on Task 17-G (`HEAD = ac8f03ed98af6eb17383f4ff56eb283d7166d844`) confirmed the root cause in [HybridRanker.build_index](../src/careermatch/matching/hybrid/ranking.py):

- Each recommendation request built fresh local dictionaries `interpreted = {}` and `titles = {}` inside `build_index()`.
- `ModelResources` reused TF-IDF, E5, ranker instances, and persistent job embeddings (`SQLiteJobCache`), but held no shared cross-request store for structured job-dependent evidence (`JobRequirements`, `RoleEvidence`, `SeniorityEvidence`).
- Across 6 sequential candidates on a 224-job synthetic pool under the pre-optimization baseline, `RequirementInterpreter.interpret` executed **1,344 times** (224 × 6) for identical unchanged postings.

## 2. Cache architecture and ownership

The bounded cache is implemented in [interpretation_cache.py](../src/careermatch/matching/hybrid/interpretation_cache.py) and owned explicitly by [ModelResources](../src/careermatch/services/resources.py):

- **Lifecycle owner:** `ModelResources.interpretation_cache` (`JobInterpretationCache`), created alongside `SQLiteJobCache` and `RLock()`. `ModelResources.reset()` clears in-memory models, rankers, and `interpretation_cache` together (`reason="resource_reset"`).
- **Storage model:** Process-local in-memory `OrderedDict` LRU (no database schema change, no persistent JSON blob store, no external service).
- **Capacity and memory bounds:** `DEFAULT_MAX_ENTRIES = 1024`, `DEFAULT_MAX_BYTES = 8 * 1024 * 1024` (8 MiB estimated serialized JSON payload budget), enforced via FIFO-tail LRU eviction on insertion. This `8 MiB` ceiling bounds the estimated serialized JSON footprint of cached evidence objects rather than imposing a hard OS or Python process-memory (RSS) limit. Entries whose own estimated serialized payload exceeds `max_bytes` are returned for the active call without evicting existing valid entries.
- **Locking and concurrency safety:** Lookups, LRU promotion (`move_to_end`), and bounded insertion/eviction run under `self._lock` (`threading.Lock`). Expensive interpretation (`compute()`) executes outside `JobInterpretationCache._lock`. A monotonic `self._generation` counter checked before insertion ensures a concurrent `clear()` or `invalidate_source()` prevents stale in-flight computations from being inserted, and exceptions during `compute()` never populate the cache.

## 3. Cache key, cached payload, and exclusions

Deterministic key computation (`job_cache_key`) hashes a `canonical_json` payload with SHA-256 (never Python's randomized `hash()`):

- `cache_version` (`"job-interp-cache-v1"`)
- `interpreter` fingerprint: `ranker_class`, `profile_version`, `interpreter_class`, `interpreter_version`, `extractor_class`, `taxonomy_sha256`, `role_catalog_sha256`
- Job provenance and structured inputs: `identity` (`source:external_id`), `source`, `source_state`, `title`, SHA-256 of `description`, `description_quality`, `required_skills`, `preferred_skills`, `years_required`, `employment_type`, and `provider_seniority` (`metadata.seniority`).

Explicitly **excluded from the cache key** (allowing safe reuse across requests):

- `posted_at`, `updated_at`, `fetched_at` (re-observing an unchanged listing preserves hits)
- UI/explanation `language` (`en` / `tr`) and `ordering_policy` (`legacy`, `coverage_adjusted`, `evidence_aware`, `evidence_grouped`)
- All candidate fields (skills, text, roles, `years_experience`, filters).

Explicitly **cached** in frozen slotted `CachedJobInterpretation` (`requirements: JobRequirements`, `role_evidence: RoleEvidence`, `seniority: SeniorityEvidence`, provenance tags, and byte estimate) — all Pydantic `ContractModel` objects with `frozen=True`. Raw description text, candidate CV text/embeddings/profiles, candidate-specific skill matches, `QualificationEvidence`, hybrid scores, ranks, and ZIP bytes are **never cached**.

## 4. Permission, freshness, and service safety boundaries

- Candidate filtering, pool selection, active deadline (`fresh_active`), and `final_validation` snapshot checks remain authoritative in [pool.py](../src/careermatch/services/pool.py) and [RecommendationService](../src/careermatch/services/recommendation.py).
- At entry to `_rank()` and whenever `final_validation` detects `pool_changed`, `_purge_revoked_cache()` checks every provider present in `interpretation_cache` via `repo.allowed(conn, provider, op)` for `("process", "display")` and immediately purges revoked provider entries (`reason="permission_revoked"`).
- Closed, expired, deleted, geographically excluded, or seniority-filtered jobs cannot re-enter results on cache hits because `ranker.build_index()` receives only jobs present in the freshly validated `pool.entries`.
- Edited jobs with updated description, title, structured requirements, or provider seniority label miss via SHA-256 key change while unaffected entries remain hits.

## 5. Synthetic workload and before-and-after measurements

Benchmarks ran with [benchmark_interpretation_cache.py](../scripts/benchmark_interpretation_cache.py) on synthetic English/Turkish job pools (using `SyntheticBackend` to isolate ranking and interpretation from E5 inference, plus a separate local E5 smoke check) with outputs written under gitignored `artifacts/task17h/`.

### 5.1 Synthetic description length distribution (characters)

| Pool size | Min | Median | P95 | Max | Mean |
|---:|---:|---:|---:|---:|---:|
| 20 | 254.0 | 688.5 | 2218.0 | 2222.0 | 861.4 |
| 100 | 121.0 | 694.5 | 2218.0 | 2247.0 | 858.7 |
| 224 | 121.0 | 697.0 | 2218.0 | 2247.0 | 852.5 |
| 500 | 121.0 | 697.0 | 2219.0 | 2248.0 | 859.5 |

### 5.2 Scale comparison (prewarmed embeddings, `tracemalloc` active during pool loop)

Note: Scale loops enabled `tracemalloc` to measure traced heap allocations simultaneously, which slows Python object allocations uniformly on both baseline and optimized runs. See Section 5.3 for un-traced end-to-end timing. Repetition counts were `5` warm repeats for `N = 20, 100, 500` and `12` warm repeats for `N = 224`; P95 values from `5` or `12` repetitions are descriptive sample quantiles rather than robust tail-latency estimates. Timing scopes are nested (`recommendation_total` includes `planning`, `repository_read`, `filter_and_select`, `lexical_index`, `semantic_index`, `job_interpretation`, `hybrid_rank`, and `final_validation`; `job_interpretation` encompasses `job_interpretation_cache_lookup`, `job_interpretation_compute`, SHA-256 key construction, and cache envelope work).

| Pool size | Baseline warm `recommendation_total` med / P95 (s) | Optimized warm `recommendation_total` med / P95 (s) | Baseline warm `job_interpretation` med (s) | Optimized warm `job_interpretation` med (s) | Warm `job_interpretation` lookup (s) | Warm calls | Speedup (total med) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 0.6968 / 0.7037 | 0.4697 / 0.4732 | 0.2068 | 0.00232 | 0.00003 | 0 / 20 hits | 1.48x (-32.6%) |
| 100 | 2.2746 / 2.4665 | 1.2518 / 1.3806 | 0.9726 | 0.01178 | 0.00016 | 0 / 100 hits | 1.82x (-45.0%) |
| 224 | 4.7378 / 4.9587 | 2.5041 / 2.5735 | 2.1746 | 0.02671 | 0.00035 | 0 / 224 hits | 1.89x (-47.1%) |
| 500 | 10.3253 / 10.4862 | 5.3882 / 5.4168 | 4.9684 | 0.06275 | 0.00099 | 0 / 500 hits | 1.92x (-47.8%) |

Cold-cache overhead on first empty-cache run (N=500 with `tracemalloc`): `job_interpretation` moved from `4.7936 s` to `5.4816 s` (`+0.688 s` for SHA-256 content keys and JSON payload sizing), immediately amortized on the second request (`5.3882 s` vs `10.3253 s`).

### 5.3 Six-candidate reuse on 224 jobs (without `tracemalloc`)

Six fictional candidates (`en_backend`, `en_frontend`, `en_ml`, `tr_data`, `en_devops`, `tr_mobile`) queried the identical unchanged 224-job pool sequentially:

- **Total `RequirementInterpreter.interpret` invocations:** **1,344 → 224** (-83.3% reduction).
- **Cold candidate 1 (`en_backend`):** `1.6688 s` total (`1.1746 s` interpretation, 0 hits, 224 misses, 224 calls).
- **Warm candidates 2–6:** `0.4536 s` to `0.5113 s` total (`0.00392 s` to `0.00497 s` interpretation, **224/224 hits, 0 misses, 0 calls** per request).
- **Total 6-request time:** **9.1586 s → 4.0894 s** (**-55.3%**, **2.24x** speedup); median request time **1.5359 s → 0.4993 s** (**-67.5%**).

### 5.4 Partial invalidation, concurrent waves, memory, and eviction bounds

- **Partial invalidation (224 jobs, 15 modified — 5 descriptions, 5 titles, 5 provider seniority labels):** `209` hits, `15` misses, `15` interpreter calls (`0.6081 s` total, `0.0750 s` interpretation).
- **Concurrent waves (`max_workers=1` preserved, 224 jobs):** Waves of 1, 2, and 4 `asyncio.gather` requests completed in `0.5140 s`, `1.0066 s`, and `1.9393 s` wall time respectively; every request recorded `224` hits / `0` misses and matched sequential candidate rankings identically.
- **Memory & eviction bound (1,200 distinct jobs exceeding `max_entries=1024`):** Cache capped cleanly at `1024` entries and `1,676,070` estimated serialized payload bytes (well under `8,388,608` bytes; not a hard process-RSS cap), recording `912` cumulative LRU evictions (`total_evictions`) across the benchmark's sequential phases: five `RecommendationService` passes with `provider_seniority` metadata filled `811` distinct entries (`0` evictions), followed by three direct `ranker.build_index` chunks across `1,200` jobs without `seniority_labels` (`provider_seniority=None`, adding `1,125` distinct keys so `811 + 1,125 - 1,024 = 912` cumulative evictions). Process RSS stayed at `229.2 MB` (224 entries, `369,480` payload bytes), `240.9 MB` (500 entries, `824,673` payload bytes), and `274.2 MB` after the 1,200-job pass (`288.1 MB` peak working set).

## 6. Exact correctness equivalence and real local E5 verification

- **Synthetic equivalence suite (32 configurations):** Zero mismatches (`eq_mismatches = 0`) across 4 candidates, all 4 ordering policies (`legacy`, `coverage_adjusted`, `evidence_aware`, `evidence_grouped`), English/Turkish languages, unrestricted and seniority-filtered runs, full `RecommendationItem` payloads, and `skill_gaps` summaries.
- **Offline real local E5 smoke (`intfloat/multilingual-e5-small`, revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, semantic ID `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953`):** Over 12 EN/TR postings and 4 candidates (`en_backend`, `en_ml`, `tr_data`, `tr_mobile`), every recommendation field and `skill_gaps` matched cache-reset reference runs identically (`exact_equivalence = true`), while warm candidates (`en_ml`, `tr_data`, `tr_mobile`) and repeated `en_backend` achieved **12/12 interpretation cache hits and 0 interpreter calls** (`0.0895 s`–`0.1418 s` total request time with preloaded E5 vs `1.6975 s`–`1.8232 s` after `reset()` page-cache E5 reload and `24.4753 s` on initial cold PyTorch/E5 load).

## 7. UI, diagnostics, historical integrity, and limitations

- **Diagnostics & UI:** [diagnostics.py](../src/careermatch/ui/diagnostics.py), [archive.py](../src/careermatch/ui/archive.py), [results.py](../src/careermatch/ui/results.py), and [i18n.py](../src/careermatch/ui/i18n.py) add distinct `interpretation_cache` request counters (`hit_rate: null` when zero lookups) and read-time shared `system_status` metrics (`scope: "process_local_shared_read_time"`) without altering existing `cache` (job vectors), triggering extra work on ZIP download, adding a 9th Streamlit page, or discarding reusable job interpretations when clearing candidate session data.
- **Historical integrity:** All four preserved historical verification procedures ran cleanly before and after implementation (`RC=0`, unchanged manifests and exploratory results).
- **Remaining limitations:** Cache is process-local (cleared on process restart); worker concurrency remains single-threaded (`max_workers=1`), queuing concurrent waves sequentially; benchmark results measure controlled synthetic workloads rather than live Jobicy production traffic; real-world acceptance evaluation (including full multi-candidate Jobicy latency/quality checks) remains assigned to Task 17-I.
