# Backend regression results

## Scope and environment

Task 16-C, 1 December 2026. The initial branch was `feature/final-hardening`, with HEAD at `3e48f2c747c0c062d17e5403a465f6d13bf223ae`, an empty index, 12 previously modified tracked files and seven untracked 16-A/B reports. Baseline from the 16-B report was 1,312 passing tests. Validation used the project Windows x64 Python 3.11.9 environment, pytest 9.2.0, NumPy 2.4.6, SciPy 1.17.1 and scikit-learn 1.9.1.

## Red and green evidence

Before editing production code, removing the explicit 1.1.0 override and blocking reads of `evaluation.json` on a cold start produced **2 failed, 1 passed in 5.77 s**, exit 1. The failures were the actual configured vector in a successful 1.1.0 recommendation and `model_unavailable` for the training-only layout. The 1.2.0 control passed.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m pytest -q tests/integration/test_experimental_profile.py tests/integration/test_recommendation_pipeline.py::test_training_only_cold_start
```

The expanded tests exercise omitted, explicit, equal and custom weights, invalid configurations, both languages, ranker identity and reset, real training-only loading, duplicate/invalid/missing/modified training data, wrong corpus or model, corrupted artifacts, runtime version drift, retry and cross-profile concurrency. Round-trip tests serialize a test-only baseline into pytest temporary storage. A separate check loaded the installed approved artifact and compared its complete exported state against the approved fit. During test development three comparisons mixed a request supplying two years of experience with a request omitting it. Holding candidate experience constant made the intended comparisons valid.

## Final commands and results

From the active checkout, using the interpreter above. Each targeted path in the loop ran as a separate command. The process environment also set `PYTHONDONTWRITEBYTECODE=1`.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$targets = @(
  'tests/integration/test_experimental_profile.py',
  'tests/integration/test_recommendation_pipeline.py',
  'tests/integration/test_tfidf_matching.py',
  'tests/integration/test_storage_status_renewal.py',
  'tests/unit/hybrid',
  'tests/unit/matching',
  'tests/unit/embeddings',
  'tests/integration/test_streamlit_app.py'
)
foreach ($target in $targets) { & $py -B -m pytest -q $target }
& $py -B -m pytest --collect-only -q
& $py -B -m pytest -q
& $py -B -m ruff check .
& $py -B -m pip check
git diff --check
git diff --cached --exit-code
git branch --show-current
git status --short
```

| Check | Result | Seconds | Exit |
|---|---|---:|---:|
| Experimental profiles | 12 passed | 10.71 | 0 |
| Recommendation pipeline | 36 passed | 21.85 | 0 |
| TF-IDF integration | 6 passed | 4.85 | 0 |
| Storage status renewal | 11 passed | 5.58 | 0 |
| Hybrid unit tests | 137 passed | 5.30 | 0 |
| Matching unit tests | 124 passed | 5.15 | 0 |
| Embeddings unit tests | 125 passed | 12.35 | 0 |
| Streamlit integration | 20 passed | 14.65 | 0 |
| Full collection | 1,336 collected | 4.99 | 0 |
| Full production suite | **1,336 passed** | **127.20** | 0 |
| Guarded offline regression | 734 passed | 79.94 | 0 |
| Ruff | Passed | 0.17 | 0 |
| pip check | Dependency requirements satisfied | 1.52 | 0 |
| Git whitespace, index, branch and status | Passed | — | 0 each |

The timed pytest rows use pytest's reported duration. The Ruff and pip rows use elapsed process time. The guarded run invoked `pytest.main(['-q', ...])` on the eight listed paths plus `tests/integration/test_resume_parsing.py`, `tests/unit/test_config.py`, `tests/unit/test_resume_validation.py`, `tests/unit/storage`, `tests/unit/providers` and `tests/integration/test_job_storage_pipeline.py`. A self-tested Python audit hook covered DNS, socket connect and send operations, permitting loopback IPC. It observed **zero external events** during the run. Native operations and other processes fall outside this guard. The Windows offline fixture was not enabled globally.

## Model, privacy and integrity evidence

- The local CPU model served all three ranker implementations in two languages. Three initial misses populated the demo jobs. The remaining eleven calls each hit all three entries. All repeat items, identities and model provenance validated. The [backend validation report](FINAL_BACKEND_AI_VALIDATION.md) records the revision, encoder identity and environment contract.
- The guarded suites covered early upload rejection, the 5 MiB application ceiling, explicit library budgets, session replacement and candidate isolation, safe serialization, job-only embeddings, provider permissions and failed observation renewal. Supplemental direct service checks used an absent E5 root, SQLite `PRAGMA query_only=ON` and an injected invalid vector. They returned separate model, storage and ranking failure statuses. Only temporary databases and mock transports were used for recommendation checks.
- Both before and after the production changes, the detached historical interpreter ran the three authoritative commands shown below and the separate relocated-private verifier. All four returned **0 on each pass**. Its 12 actual module origins matched the owner-local recovery inventory. Comparison against the recovery record covered all 310 detached tracked files, both copies of the 8-file private input and 40-file result inventories, 22 local model files in each model tree, lexical and development artifacts. The active manifests, training file, provider permissions and recommendation configuration matched the detached originals.
- Original manifest SHA-256 `019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0`, revised manifest `cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38`, published private result `f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f`. All comparisons used existing files and verification mode. The [historical reproduction record](HISTORICAL_REPRODUCIBILITY.md) explains which private-resource path each verifier exercises.

```powershell
& $historicalPython -I -B scripts/evaluate_model_quality.py verify-original
& $historicalPython -I -B scripts/evaluate_model_quality.py verify --manifest configs/quality_freeze_15b1.json
& $historicalPython -I -B scripts/evaluate_exploratory.py verify
& $historicalPython -I -B $restoredLauncher
```

## Final working tree and phase decision

The branch and HEAD match the initial state. The final index is empty. There are **17 modified tracked files and nine untracked reports**. The 16-C edits are `src/careermatch/matching/corpus.py`, `src/careermatch/services/resources.py`, `src/careermatch/services/recommendation.py`, `tests/integration/test_experimental_profile.py`, `tests/integration/test_recommendation_pipeline.py` (also contains prior 16-B work), and `docs/RECOMMENDATION_SERVICE.md`. The two new reports are this file and `docs/FINAL_BACKEND_AI_VALIDATION.md`. The other working-tree entries predate this phase. The four 16-A and three 16-B report hashes match their previous records. Python tokenization over added lines found zero comment tokens.

H01 and H03 meet the 16-C acceptance checks. Task 16-D can begin. H04 remains open and B11/B12 remain assigned to 16-F. Remote CI, alternate runtime matrices, browser sign-off and deployment load were outside this local validation. No dependency upgrade, scoring run, operational synchronization or historical artifact publication took place.
