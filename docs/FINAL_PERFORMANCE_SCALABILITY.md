# Performance and scalability of the final recommendation service

## Measurement protocol

Recorded before executing the study on 1 December 2026. H07 concerns repeated index and pool work and the service's single ranking worker. H04 concerns native PDF extraction bounds. This study measures their operational impact on one Windows CPU host.

Use nested synthetic pools of 3, 20, 50, 100, 250, 500 and 501 jobs, stable numeric identities, seed 1605, eight technical roles and both languages. Keep primary postings fresh, globally eligible and comparable in length distribution. Use separate mixed-eligibility, expiry and mock-provider fixtures for reliability. Use the production legacy service, approved local E5 and lexical artifact, local-only mode, a fixed observation clock, production budget 500 and Top-K 10. Observe actual selected and returned counts. No private evaluation data enters these workloads.

Use a new Python worker for each scale. At 20 jobs use three independent empty-cache processes, one fresh process reopening compatible vectors, one excluded warm-up and twenty identical warm requests. Use three measured warm requests at the other scales. Use thirty distinct-candidate requests and concurrency waves of one, two and four on the representative pool. Compare independent services as a separate configuration. Check full returned records and provenance against deterministic references with absolute numeric tolerance 1e-5. At representative scale also compare the entire 20-job order in a separate Top-K 20 experiment. Force recomputation with initialized resources for a comparable cache comparison. Start each larger workload serially, with a 480-second worker timeout and a sampled 3 GiB private-commit stop limit on Windows.

Measure monotonic elapsed request time from the call to return. Record nested service and cache stages without adding them. Keep candidate construction, fixture generation and database seeding outside request latency. Record process CPU, Windows working set, process lifetime peak working set and current private commit separately. Parent sampling is process-local and excludes child processes. The OS page cache and other machine activity are uncontrolled. Record all observations, including failures. Report sample SD for n ≥ 2 and descriptive nearest-rank P95 for n ≥ 20. Raw durations are seconds. No outlier exclusion. Report smoke timings, process startup, and request timings separately.

Use a temporary directory for all databases. Preserve only sanitized measurements under a unique Git-ignored run directory. Benchmark results describe engineering costs on this workload. They do not measure ranking quality or production user capacity.

## Environment and workload

Windows x64 build 26200, Intel Core i7-12700H (14 physical cores, 20 logical processors), 16,437,140 KiB visible RAM, 2,973,048 KiB initially available and 308.19 GiB free disk. The project venv used Python 3.11.9, torch 2.15.0+cpu, Transformers 4.57.6, NumPy 2.4.6, SciPy 1.17.1, scikit-learn 1.9.1 and Streamlit 1.67.0. Local E5 ran with four CPU threads, batch size 16 and 384 float32 dimensions. The complete package inventory is in environment.json.

The workload cycles through backend, frontend, full-stack, mobile, data, ML, infrastructure and QA jobs, both languages, full-time and contract work, preferred skills, alternatives and missing requirements. Per-ID length variation uses seed 1605. The primary study keeps all observations fresh and eligible. Mixed geography, expiry and recovery use separate fixtures. The service reported the approved local E5 revision 614241f622f53c4eeff9890bdc4f31cfecc418b3 and lexical ID 16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821. RRF uses 0.40 lexical, 0.60 semantic and k=10. Legacy uses retrieval/skills/experience/role weights of 0.50/0.35/0.10/0.05.

## Startup and representative request distributions

One instrumented local launch returned a server process handle in 5.5 ms. Health was ready after 1.225 s. Chrome saw a usable Overview after 7.504 s including driver startup, or 4.342 s from browser navigation. The first server sample used 225.7 MiB resident memory. Overview also passed a separate test with fail-on-call guards on encoder construction, ranker access, TF-IDF fitting and provider synchronization.

| 20 jobs | n | Median s | Mean s | Min s | Max s | Sample SD s | P95 s |
|---|---|---|---|---|---|---|---|
| Fresh process, empty vectors | 3 | 6.5754 | 8.8170 | 6.4529 | 13.4226 | 3.9891 | — |
| Cached, same candidate | 20 | 0.0872 | 0.0921 | 0.0842 | 0.1163 | 0.0097 | 0.1106 |
| Initialized, full recomputation | 3 | 0.2602 | 0.2594 | 0.2519 | 0.2662 | 0.0072 | — |
| Distinct candidates, cached | 30 | 0.0876 | 0.0937 | 0.0845 | 0.1848 | 0.0189 | 0.1134 |

A new process with persistent vectors took 6.265 s including 6.120 s for encoder initialization. All 20 jobs hit. Cold measurements varied considerably, especially the first three-job process. With one cold observation at most sizes, raw cold times cannot establish monotonic scaling.

## Measured job-pool scaling

| Stored | Fresh | Eligible | Selected | Omitted | Scored | Returned | Cold s | Warm median s | Cold batches | Peak WS MiB | Fresh check ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 3 | 3 | 3 | 0 | 3 | 3 | 30.224 | 0.114 | 1 | 838.0 | 3.53 |
| 20 | 20 | 20 | 20 | 0 | 20 | 10 | 13.423 | 0.155 | 2 | 857.0 | 7.19 |
| 50 | 50 | 50 | 50 | 0 | 50 | 10 | 14.698 | 0.247 | 4 | 859.4 | 16.87 |
| 100 | 100 | 100 | 100 | 0 | 100 | 10 | 16.218 | 0.346 | 7 | 861.0 | 12.95 |
| 250 | 250 | 250 | 250 | 0 | 250 | 10 | 10.442 | 0.299 | 16 | 868.1 | 27.81 |
| 500 | 500 | 500 | 500 | 0 | 500 | 10 | 10.827 | 0.465 | 32 | 872.6 | 108.30 |
| 501 | 501 | 501 | 500 | 1 | 500 | 10 | 14.305 | 0.484 | 32 | 871.7 | 54.58 |

Each scale warm median uses three observations. Each final column uses twenty unchanged local snapshot checks. The selected-pool fingerprints and per-request cache and resource counters are in scalability.csv and requests.csv. Windows working-set peaks are process lifetime high-water marks.

## Embedding cache and stage costs

The initialized 20-job Top-K 10 comparison gave 2.98× speedup and 66.49% less total latency using the ratio of medians. Forced misses retain lookup work and suppress persistent writes. Three full recomputations with Top-K 20 reproduced the complete cached order, explanation, requirement evidence, configured/effective weights and provenance under absolute tolerance 1e-5. The separate encoder-identity probe used synthetic backends and observed 20 misses on first use and 20 hits on repeat in each namespace.

| Case | Hits | Misses | Hit rate | Recomputed | Job batches | Lookup ms | Encode ms | Request s |
|---|---|---|---|---|---|---|---|---|
| cold | 0 | 20 | 0.0% | 20 | 2 | 2.82 | 197.26 | 6.451 |
| warm | 20 | 0 | 100.0% | 0 | 0 | 12.39 | 0.00 | 0.088 |
| partial | 15 | 5 | 75.0% | 5 | 1 | 12.84 | 64.74 | 0.166 |
| invalid_vector | 19 | 1 | 95.0% | 1 | 1 | 10.91 | 14.87 | 0.112 |
| changed_passage | 19 | 1 | 95.0% | 1 | 1 | 11.39 | 17.83 | 0.117 |
| inserted | 20 | 1 | 95.2% | 1 | 1 | 11.58 | 17.40 | 0.118 |
| reset | 21 | 0 | 100.0% | 0 | 0 | 13.26 | 0.00 | 1.656 |

| 500-job stage | Cold ms | Warm median ms |
|---|---|---|
| planning | 4.16 | 4.15 |
| synchronization | 0.00 | 0.00 |
| filter_and_select | 5.01 | 4.83 |
| repository_read | 47.53 | 47.17 |
| tfidf_initialization | 11.15 | — |
| encoder_initialization | 6244.37 | — |
| lexical_index | 47.23 | 44.82 |
| semantic_index | 4159.00 | 82.21 |
| job_interpretation | 52.93 | 49.77 |
| candidate_evidence | 0.84 | 0.97 |
| candidate_encoding | 12.08 | 12.06 |
| retrieval | 138.27 | 141.48 |
| structured_matching | 15.19 | 13.88 |
| hybrid_score | 4.29 | 4.50 |
| sorting | 1.28 | 1.33 |
| explanation_and_output | 2.07 | 1.97 |
| hybrid_rank | 162.79 | 164.77 |
| final_validation | 53.82 | 52.95 |
| recommendation_total | 10824.91 | 462.98 |

The 500-job cold call consumed 22.50 process CPU seconds. The warm median consumed 1.05 CPU seconds. Candidate encoding and explanation work are nested within ranking. The unchanged warm request still builds the job indexes, interprets requirements and validates the final local snapshot.

## PDF and DOCX processing

| Case | Bytes | Chars | Status | Validate ms | Extract ms | Normalize ms | Skills ms | Total ms | Peak WS MiB |
|---|---|---|---|---|---|---|---|---|---|
| at_limit | 5242880 | 50 | ready | 1.490 | 6.371 | 0.013 | 0.476 | 10.556 | 210.3 |
| columns | 1006 | 86 | ready | 0.395 | 0.998 | 0.018 | 0.638 | 4.196 | 200.2 |
| corrupt | 26 | 0 | invalid_resume | 0.320 | — | — | — | 0.337 | 197.6 |
| long | 36685 | 6099 | ready | 37.272 | 6.581 | 0.828 | 37.412 | 86.529 | 210.5 |
| multiple | 2859 | 310 | ready | 0.658 | 1.712 | 0.055 | 2.009 | 6.992 | 200.1 |
| oversize | 5242881 | 0 | invalid_resume | 0.325 | — | — | — | 0.342 | 197.6 |
| scan | 3677 | 0 | insufficient_resume_text | 0.363 | 0.494 | — | — | 0.875 | 199.8 |
| single | 802 | 50 | ready | 0.536 | 1.118 | 0.013 | 0.458 | 4.489 | 200.2 |
| unicode | 36637 | 60 | ready | 36.227 | 6.705 | 0.030 | 0.710 | 47.305 | 213.9 |

Each row uses three analyses in a disposable process. The 5 MiB padded synthetic PDF was accepted with PDF_REPAIRED. The over-limit input stopped before native extraction. H04 remains open because ordinary documents cannot establish an upper bound on native PDF allocations.

## SQLite, resource use and concurrency

At 500 jobs the database grew from 1,171,456 to 2,306,048 bytes. The vectors account for 768,000 bytes at 1,536 bytes per job. WAL and SHM each occupied zero bytes at the recorded closed-connection snapshots. Identity and freshness queries used the primary and status/check-time indexes, with indexed provenance lookup. SQLite also used a temporary B-tree for freshness ordering. Integrity, foreign-key and orphan checks passed.

| Synthetic storage jobs | Insert ms | Unchanged ms | Renew ms | Fresh read ms | Cache lookup ms | Expired cleanup ms |
|---|---|---|---|---|---|---|
| 100 | 25.89 | 27.65 | 12.81 | 10.55 | 19.75 | 12.03 |
| 1000 | 161.55 | 157.63 | 39.94 | 92.53 | 95.31 | 31.16 |

All 30 sequential requests succeeded. Candidate encoding ran 30 times, E5 initialization ran zero times and all 600 job lookups hit. The database stayed at 167,936 bytes. Working set went from 859.0 to 861.2 MiB across the sequence. The 20-job stage probe measured the following process values. The probe excludes child processes. Native memory is included. These samples do not establish an object leak.

| Real E5 probe | Working set before / after MiB | Private commit before / after MiB | CPU s |
|---|---|---|---|
| ranker | 224.5 / 749.1 | 1416.8 / 2773.3 | 5.641 |
| _job_documents | 749.2 / 860.9 | 2773.3 / 2809.8 | 0.875 |
| encode_candidate | 861.2 / 861.3 | 2809.8 / 2809.8 | 0.047 |
| cold | 224.3 / 861.9 | 1416.7 / 2842.1 | 6.797 |
| ranker | 861.9 / 861.9 | 2842.1 / 2842.1 | 0.000 |
| encode_candidate | 861.9 / 861.9 | 2842.1 / 2842.1 | 0.000 |
| warm | 861.9 / 861.9 | 2842.1 / 2842.1 | 0.344 |

| Clients | Services | Successful | Wave s | Completed/s | Max queue s | Peak WS MiB |
|---|---|---|---|---|---|---|
| 1 | One | 1 | 0.088 | 11.32 | 0.000 | 862.8 |
| 2 | One | 2 | 0.176 | 11.38 | 0.080 | 862.8 |
| 4 | One | 4 | 0.345 | 11.61 | 0.241 | 862.8 |
| 2 | Two sharing one model | 2 | 0.189 | 10.57 | 0.000 | 863.4 |

Concurrent results matched each candidate's sequential reference. Separate services shared the model lock. Immediately before and after resource reset the isolated worker showed 2810.8 and 2810.8 MiB private commit. The next request reused all 21 vectors. A longer combined run exceeded the 3 GiB budget, sampling 3,626,258,432 private bytes after 31.99 s. The final sequence/concurrency and reset/cache experiments ran in separate supervised processes. Independent model replicas and sustained load remain unverified.

## Passive freshness and decision

On two connected Chrome tabs, four valid checks occurred over 33.5 s, approximately 15 s apart per session. Each issued four SELECTs. Median check time was 3.49 ms. During this window there were zero full reruns or recommendation calls. The two stale notices appeared 8.95 and 12.02 s after the clock advanced. Each invalidation triggered one full rerun. The next 18 s contained zero checks or requests. Explicit regeneration succeeded. Browser scheduling limits extrapolation to suspended sessions.

H07 remains a throughput constraint. Loading E5 and encoding jobs dominate cold requests. Warm ranking still consumes CPU for index preparation and bounded pool validation. Worker serialization kept throughput near eleven requests per second in the short 20-job waves and introduced a 0.241 s maximum queue wait with four clients. Reusing an index or bypassing a validation read would require evidence of equivalent permissions, job versions and freshness under concurrent edits. There was no demonstrated latency target breach or verified safe optimization. Production code, locking, schema and ranking were retained. The cache comparison measures an existing feature. It is not a before/after production code claim.

The [reliability record](FINAL_RELIABILITY_TEST_RESULTS.md) identifies the commands, artifacts, failed attempts and release limits.

## Post-Task 17-F job interpretation cache optimization (Task 17-H)

Task 17-H adds a bounded process-local LRU `JobInterpretationCache` owned by `ModelResources` (`1024` entries, `8 MiB` payload cap) without altering the December 1 historical measurements above, ranking workers (`max_workers=1`), or final snapshot validation. On a separate synthetic benchmark across 6 sequential candidates over 224 varied English/Turkish postings, actual `RequirementInterpreter.interpret` invocations dropped from `1,344` to `224` (`-83.3%`), warm candidates dropped interpretation duration to `0.0039–0.0050 s` (`224/224` hits, `0` calls), and end-to-end 6-candidate total duration dropped from `9.1586 s` to `4.0894 s` (`2.24x`). See [RW07 interpretation cache validation](REAL_WORLD_JOB_INTERPRETATION_CACHE_VALIDATION.md).
