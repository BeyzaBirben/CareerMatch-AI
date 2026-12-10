# Final reliability and recovery results

Task 16-E ran on feature/final-hardening at 3e48f2c747c0c062d17e5403a465f6d13bf223ae. The initial index was empty with 22 tracked modifications and 12 untracked files from prior phases. All experiments used synthetic jobs and resumes in temporary demo databases. External provider scenarios used mocked transports.

## Failure detection and recovery

| Probe or recovery step | Expected | Observed | Safe warnings / codes | Elapsed ms |
|---|---|---|---|---|
| missing storage | storage_unavailable | storage_unavailable | — | 6.9 |
| empty storage | empty_local_pool | empty_local_pool | — | 8.0 |
| unverified | no_fresh_active_jobs | no_fresh_active_jobs | — | 8.1 |
| empty/unverified recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 90.8 |
| filter exclusion | no_jobs_matching_filters | no_jobs_matching_filters | — | 19.9 |
| filter recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 47.3 |
| locked writer | storage_unavailable | storage_unavailable | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 98.3 |
| lock recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 92.4 |
| absent training | model_unavailable | model_unavailable | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED, INVALID_TRAINING_CORPUS | 7.5 |
| invalid lexical artifact | model_unavailable | model_unavailable | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED, INVALID_TFIDF_ARTIFACT | 23.2 |
| lexical recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 79.0 |
| corrupt vector recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 61.6 |
| missing local E5 | model_unavailable | model_unavailable | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 27.8 |
| restore approved E5 | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 6413.6 |
| changed pool | pool_changed | pool_changed | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 59.9 |
| changed pool recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 52.8 |
| timeout | failed | failed | timeout | 47.1 |
| partial | partial | partial | timeout | 52.2 |
| successful retry | complete | complete | — | 49.1 |
| deferred | deferred | deferred | — | 3.0 |
| rate limit | rate_limited | rate_limited | rate_limited, deadline | 45.7 |
| cooldown | deferred | deferred | — | 3.0 |
| provider retry | complete | complete | — | 46.9 |
| provider recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 56.1 |
| cancelled transport | CancelledError | CancelledError | — | — |
| expired lease recovery | complete | complete | — | 65.2 |
| interrupted recovery | success | success | FEWER_ELIGIBLE_JOBS_THAN_REQUESTED | 53.8 |

The lock probe held a writer transaction with a 50 ms busy timeout. Releasing the transaction allowed the next recommendation. A cancelled mocked synchronization propagated CancelledError and left its lease active until expiry. Advancing the test clock allowed the next sync and recommendation. This recovery relies on lease expiry; instant cancellation cleanup was not observed. Geographic exclusion, cooldown, changed snapshots and invalid/oversized resume replacement also passed the service and UI regression suites. An invalid replacement cleared that candidate's old results.

The successful cache run measured 15 hits and five misses for a partial cache. A corrupt vector and an edited job each caused one recomputation. Insertion caused one miss. Resource reset reused all 21 job vectors. A new process reused the twenty vectors in its existing temporary database. Changing the isolated backend identity produced separate namespaces. A 20-job all-results comparison checked every returned field, including numeric, explanatory and provenance fields. Concurrent English/Turkish responses matched their respective sequential candidate references. The persistent database checks found no candidate marker, checked profile UUID, orphan vector or foreign-key violation.

## Run lineage and reproduction

The main artifact directory is artifacts/final-performance/20261201T122016Z-ddf8e36e. Its nine scale, cold and restart workers succeeded. The combined study worker was stopped by the supervisor, so that invocation exited 1. The final supplemental run 20261201T122913Z-28f934f4 completed both 20-study and 20-cache workers and exited 0. The report joins those successful records explicitly. Earlier attempts exposed an unsupported benchmark role, memory pressure, and an edited fixture submitted with the same observation timestamp. The repository correctly rejected the conflicting observation. The final harness uses catalog roles, separates experiments and submits the edit with a later observation. The production rules were preserved.

Run these commands in PowerShell at the project root. A new benchmark creates its own run ID. For a fresh successful full run the report and diagnostic commands can use that ID; the archived two-run reporting invocation below reproduces the measured source selection. Output directories are exclusive. Existing reports are protected from overwrite. For an archived run use its existing generated tables.

```powershell
$py = (Resolve-Path .venv\Scripts\python.exe).Path
$env:PYTHONPATH = (Get-Location).Path
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& $py -B scripts/benchmark_final_performance.py --smoke
& $py -B scripts/benchmark_final_performance.py --full
& $py -B scripts/benchmark_final_performance.py --study
$mainRun = '20261201T122016Z-ddf8e36e'
$studyRun = '20261201T122913Z-28f934f4'
$raw = Join-Path 'artifacts/final-performance' $mainRun
& $py -B scripts/benchmark_final_diagnostics.py $mainRun
& $py -B scripts/report_final_performance.py $mainRun --study-run $studyRun
& $py -B "$raw/browser/run_browser.py"
& $py -B "$raw/verify_recovery.py"
& $py -B "$raw/stage_probe.py"
& $py -B -m pytest --collect-only -q
& $py -B -m pytest -q
& $py -B -m ruff check .
& $py -B -m pip check
git diff --check
git diff --cached --exit-code
git branch --show-current
git status --short
```

The guarded target invocation used the following complete argument list, recorded by the test runner.

```powershell
& $py -B artifacts\final-performance\20261201T122016Z-ddf8e36e\offline_guard.py tests/unit/embeddings tests/unit/hybrid tests/unit/matching tests/unit/providers tests/unit/storage tests/unit/ui tests/unit/test_final_performance.py tests/unit/test_pdf_parser.py tests/unit/test_docx_parser.py tests/unit/test_resume_validation.py tests/integration/test_app.py tests/integration/test_hybrid_matching.py tests/integration/test_jobicy_matching.py tests/integration/test_job_storage_pipeline.py tests/integration/test_public_job_providers.py tests/integration/test_recommendation_pipeline.py tests/integration/test_resume_parsing.py tests/integration/test_semantic_matching.py tests/integration/test_storage_status_renewal.py tests/integration/test_streamlit_app.py tests/integration/test_tfidf_matching.py tests/integration/test_experimental_profile.py
```

| Gate | Result | Process wall s | Exit |
|---|---|---|---|
| collection | 1350 tests collected in 5.30s | 6.72 | 0 |
| targeted_guarded | 780 passed in 53.34s / external_events 0 | 56.34 | 0 |
| full | 1350 passed in 68.82s (0:01:08) | 70.04 | 0 |
| ruff | All checks passed! | 0.15 | 0 |
| pip | No broken requirements found. | 1.64 | 0 |

The 780-test guard blocked external Python DNS, connect and send operations while allowing loopback. Its self-test passed and it observed zero external events in pytest. The benchmark used offline model flags and local files. The browser driver allowed requests to its loopback origin. These checks do not establish an OS-wide network policy for native code or uninstrumented children.

## Artifacts, historical integrity and release limits

The main run contains environment and benchmark configuration JSON, per-worker JSON, stage resources, startup and browser timing traces, nine parser case files, SQLite query plans, recovery CSV/JSON and regression logs. The tables-and-figures folder contains requests, latency_statistics, scalability, concurrency, freshness and parsing CSVs, summary.json and ten figures in both PNG and SVG. They cover cold/warm latency, scale, cache, stage costs, peak working set, concurrency, sequential latency and memory, local freshness, and database growth. The plotting tool round-tripped CSV rows and plotted the same in-memory observations. All raw output stays under the ignored artifacts directory.

Before and after this phase the detached historical interpreter ran verify-original, the revised manifest verifier, existing exploratory-result verification and the relocated-private-resource verifier. All four returned 0 on both passes. Comparisons covered 310 historical tracked files, both model trees, original and restored private inputs/results, lexical assets, provider configuration and production ranking configuration. The three established digests follow. The [historical procedure](HISTORICAL_REPRODUCIBILITY.md) gives the exact four invocations.

| Identity | SHA-256 |
|---|---|
| Original manifest | 019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0 |
| Revised manifest | cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38 |
| Published exploratory result | f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f |

H07 is quantified for this host and workload. H04 remains open for native parsing of untrusted PDFs. The memory budget stop and worker serialization limit multi-user deployment claims. These outcomes allow the 16-F dependency and delivery checks to begin. B11/B12 remain assigned to 16-F. No release capacity or hiring-effectiveness claim follows from these runs.
