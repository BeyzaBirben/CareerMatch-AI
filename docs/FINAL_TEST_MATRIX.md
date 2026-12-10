# Final test and acceptance matrix

Revision `3e48f2c`, Windows, project Python 3.11.9. The standard suite completed **1,300 tests in 57.97 seconds**. These are behavior checks. Line and branch coverage were not measured because the existing environment did not have coverage.py. The only model inputs permitted for new diagnostic probes were synthetic. Reports below distinguish current executions, earlier recorded evidence and proposed tests.

### Executed checks

| Root command (project interpreter) | Exit | Observed result |
|---|---:|---|
| `python -m pytest -q` | 0 | 1,300 passed, same test count as previous baseline |
| `python -m ruff check .` | 0 | All checks passed |
| `python -m pip check` | 0 | No broken requirements |
| `python -B scripts/evaluate_model_quality.py verify-original` | 0 | Original source archive and development binding verified |
| `python -B scripts/evaluate_model_quality.py verify --manifest configs/quality_freeze_15b1.json` | 0 | experimental-1.2.0 with the expected digest |
| `python -B scripts/evaluate_exploratory.py verify` | 0 | Existing result envelope, resources and input bindings verified |
| Independent raw file SHA-256 | 0 | Existing result equals `f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f` |

Hugging Face offline flags were set for runtime checks. The full suite exercises the project-provided synthetic tests, including temporary engineering simulations. It does not constitute a new private scoring run. Before and after the suite, aggregate SHA-256 over sorted relative path, NUL separator and SHA-256 of each file matched for the private frozen package (8 files), published result directory (40) and repository artifacts tree (95). No private payload or filename manifest is included here.

Windows package inventory relevant to interpretation: Streamlit 1.67.0, Pydantic 2.14.3, pydantic-settings 2.16.3, HTTPX 0.28.1, PyMuPDF 1.28.2, python-docx 1.2.0, lxml 6.1.3, Matplotlib 3.11.2, pytest 9.2.0 and Ruff 0.17.5. Numerical and model versions are in the freeze-impact map. Core package metadata permits Python >=3.11; ordinary CI tests 3.11 on Ubuntu. No extrapolation to every later Python version.

### Source-to-test map

Test paths below are relative to `tests/`. A proposed case is an acceptance target, not a claim that every related assertion is missing.

| Contract or path | Existing passing evidence | Remaining or extension scenario |
|---|---|---|
| Dataset permission, loader and redaction | `unit/test_dataset_{acquire,audit,loader}.py`, `integration/test_dataset_pipeline.py`: gate acquisition, parse synthetic CSV, aggregate quality | Fresh clone with no external datasets; check report and log output for synthetic sensitive markers. |
| Configuration, common types, identity, private serialization | `unit/test_config.py`, `unit/test_schemas.py`, `unit/services/test_contracts.py`: typed settings, UTC, safe representation and export | H02 effective limit at the public application entry. Check nested results, exception chains and public status fields for the same privacy boundary. |
| Bounded upload and native parsing | `unit/test_resume_validation.py`, `test_pdf_parser.py`, `test_docx_parser.py`, `test_text_normalization.py`, `integration/test_resume_parsing.py`: bad name/type, bounded reads, cursor restoration, ZIP limits, protected/malformed documents, tables, Unicode and image-only input | H02 configured boundary; H04 benign, externally resource-limited parser measurement; H05 retain OCR guidance through the service. |
| Skill evidence | `unit/test_skill_{taxonomy,normalization,context,evidence,extraction,evaluation}.py`, `integration/test_skill_pipeline.py`: alias resolution, ambiguous terms, offsets, positive/learning/negated mentions | Combine Turkish diacritics, multiline evidence, a negated alias and explicit exclusion in a complete browser flow. |
| Planning | `unit/planning/`, `integration/test_candidate_query_planning.py`: accepted/excluded skills, roles, filters and bounded queries | Distinguish unset, explicitly empty, rejected and unknown preferences after language or source changes. Assert provider sees no candidate query. |
| Lexical inference and persistence | `unit/matching/`, `integration/test_tfidf_matching.py`: preprocessing, fit, identity, sparse retrieval, validated JSON and evaluation | H03 training-only startup and identity policy across dependency versions. Keep the evaluation split contamination checks independently. |
| Semantic inference and cache | `unit/embeddings/`, `integration/test_semantic_matching.py`: model metadata, chunk limits, invalid vectors, ranking and synthetic backend | Missing local assets on each supported OS. Verify a synthetic encoder is rejected with live storage; compare warm and cold job IDs with candidate cache disabled. |
| Fusion, missing evidence and explanations | `unit/hybrid/`, `integration/test_hybrid_matching.py`, `integration/test_recommendation_pipeline.py::test_high_relative_score_only_text` | Inspect both languages for retrieval-only limitations, unavailable channel, tied ranks and no assessed component. Confirm a high score cannot be read as a qualification percentage. |
| Research profiles and frozen evaluation | `integration/test_experimental_profile.py`, `test_corrective_hardening.py`, `test_exploratory_runner_cli.py`, `unit/test_{model_quality,exploratory_runner}.py`: explicit research configuration, synthetic preflight, changed inputs, atomic publication | H01 use the public profile name with no explicit weights; H06 owner restore under an alternate root. Preserve separation of validation and inference. |
| Providers, public HTTP and permissions | `unit/providers/test_ats_{catalog,http,records}.py`, `test_jobicy.py`, `integration/test_public_job_providers.py`, `test_jobicy_matching.py`: mock transport, disabled boards, pagination/limits, status and geographic restrictions | Use recorded synthetic transitions: redirect, malformed cursor, timeout, missing status, revocation during ranking. Guard external egress for the whole suite including child processes. |
| Storage, sync and permissions | `unit/storage/test_repository.py`, `test_cache.py`, `integration/test_job_storage_pipeline.py`, `test_storage_status_renewal.py`: lease fencing, fair bounded renewal, stale/partial states, restarts, cache validity | Two isolated processes contending at the six-hour boundary, interrupted refresh and read-only/unavailable storage; assert no candidate persistence and no stale promotion. |
| Recommendation orchestration | `integration/test_recommendation_pipeline.py`: model failure/recovery, concurrent sessions/privacy, top-K, final snapshot invalidation, empty and filtered pools | Confirm timings and cache counts remain per-request under queue pressure. Retain separate outcomes for missing DB, missing model, expired status and partial sync. |
| Streamlit UI | `integration/test_app.py`, `test_streamlit_app.py`, `unit/ui/test_workflow.py`: navigation, real synthetic uploads, one-session clearing, edit invalidation, original links and stale pool | Browser-level focus, actual file picker/reset, narrow layouts, long translations, assistive technology and long-lived tabs. AppTest does not reproduce browser layout. |

### Security test boundaries for B

Use tiny synthetic documents, job text and sentinel strings only. Exercise the normal upload entry point, safe size/type rejection, XML/ZIP protections and error translation without constructing weaponized samples. For native resource tests, use an isolated worker with a supervising time and memory limit; establish bounds using ordinary documents and stop at the agreed budget. Run parallel sessions with distinct synthetic identifiers. Inspect only authorized synthetic output, test SQLite tables, API requests, displayed exceptions and captured logs. Confirm no resume text, filename, candidate vector or private preference crosses these boundaries. Exercise provider deny/redirect paths only with injected transports. OS-level ACL or advisory findings need independent evidence and applicability assessment. No production database mutation is needed.

### Prioritized real-browser checklist for D

| Priority and pages | Steps and observable acceptance |
|---|---|
| 1. Resume analysis, skills/profile and preferences | Two independent browser contexts. Upload distinct synthetic files. Analyze, exclude one skill, add one, select a role, confirm, change a preference and check invalidation. Replace upload and clear in one context; the other remains intact. A scan-only document gives localized recovery. Check TR and EN. |
| 1. Matches and skill-gap analysis | Use only demo transport. Compare a normal card, retrieval-only card, no evidence, no eligible job, unavailable model and partial refresh. Expire or revoke a fixture after ranking and revisit both views: no current links or actionable gaps from an invalid snapshot. Verify the displayed score/coverage distinction and original source. |
| 1. Overview and system status | Check source label, explicit sync consent, loading and retry, local-empty and unavailable-store messages. Visit the status page without contacting a provider. Switching source resets the current candidate. Methodology must explain the production profile and the research/demo distinction. |
| 2. All eight pages | Keyboard-only navigation, uploader and dialogs, focus after reruns, labels and status announcements, 200% zoom, readable contrast, text alternatives to bars. Check 1440×1000, 768×1024 and 390×844 with long TR/EN job titles. Compare persistent tab versus fresh session and validate no horizontal clipping of controls. |
| 3. Record evidence | Use disposable fixtures, redact local file paths from screenshots/logs; record browser, viewport, language, source and observed result. Recheck at least one second browser if the delivery claims compatibility. |

STREAMLIT_UI records prior real Chrome runs at those widths. They are historical results; this audit used source inspection and AppTest. Assistive technology, two independent real browsers, assistive navigation and the final revised UI remain pending.

### Resource and performance matrix for E

Use identical synthetic job text, deterministic IDs, candidate and clock; retain the same hardware, model revision, packages and CPU thread settings across comparisons. Use synthetic encoder and, only when separately authorized and already installed, local real E5 in distinct series. Use temporary SQLite databases, with identical records and age distribution.

| Condition | Procedure | Record |
|---|---|---|
| Startup | Fresh process, no UI cache; first candidate analysis separately from first recommendation | Import/startup wall time, parser text stage, skill extraction and peak process RSS |
| Cold, warm and restart | Empty job-vector cache; repeat unchanged pool in-process; restart process with preserved temporary job cache; change a subset of passages | Actual hit/miss/write counts, model initialization, DB selection, vector preparation, index build, candidate inference, hybrid rank, final validation and total |
| Pool size | Propose 1, 20, 100 and 500 eligible synthetic jobs plus an over-budget population. Hold requested K constant, vary text length/chunks separately | Selected/omitted counts, memory high-water mark, stage times, index and candidate encoding calls, rank identity stability |
| Concurrent and UI | One request then 2 and 4 independent synthetic sessions, idle and changing pool. Measure refresh and display reruns separately | Queue wait versus worker time, full response latency, peak RSS, stale-result outcome, per-request cache accounting and absence of cross-session leakage |

Warm up explicitly, record sample count and per-run data, summarize median and tail only when repetitions support it. Report process RSS including native libraries; Python allocation tracking alone misses native model memory. Cache-only and total latency have different denominators. Publish no deployment performance guarantee until the deployment target and acceptance thresholds are agreed.

### Cross-platform and final acceptance

1. F must start from pristine Linux and Windows checkouts, no private files, production DB, credentials, existing venv, historical artifacts or E5. Install only `.[dev,baseline,evaluation]`; validate collection, full tests, Ruff and pip. Preserve Git metadata for the ignore tests. No new CI run was observed during A.
2. Run the suite with external egress denied after dependency installation. Confirm the guard covers subprocesses and allows necessary local IPC. Verify guard enforcement itself with a controlled local test. Optional model validation is separate from ordinary quality CI.
3. Start Streamlit and complete the synthetic-encoder demo in both languages; distinguish real-model demo setup, uninitialized operational storage, an empty local pool and absence of model weights. Confirm passive page navigation sends no operational request.
4. Verify offline recovery of the historical environment in a separate owner-controlled location. Artifacts are optional for the ordinary application and required for the relevant historical verification. Preserve every anchor in [the plan](FINAL_HARDENING_PLAN.md).
5. G requires H01 closed, B security dispositions recorded, D browser cases and E measurements completed for the intended release, F clean-environment evidence, and no unreviewed tracked changes, private artifacts or unresolved high-impact behavior. Passing 1,300 tests alone does not satisfy those gates.

### Order sensitivity and the Windows network guard

A second run passed all **1,300** tests with all **67 test modules in reverse path order** (100.00 s, exit 0). This tests one alternate order. It does not prove independence from every ordering or timing condition. Running the same ordered modules with the existing socket fixture applied to every test gave **122 failed, 1,178 passed and 54 warnings** (100.97 s, pytest exit 1). This was an additional diagnostic, separate from the successful standard suite.

Reproduction from the checkout root in PowerShell, with the existing virtual environment:

```powershell
$testModules = Get-ChildItem tests -Recurse -Filter 'test_*.py' | Sort-Object FullName -Descending | Select-Object -ExpandProperty FullName
.\.venv\Scripts\python.exe -m pytest -q @testModules
.\.venv\Scripts\python.exe -m pytest -q -o usefixtures=offline_network @testModules
.\.venv\Scripts\python.exe -m pytest -q -o usefixtures=offline_network tests/unit/providers/test_jobicy.py::test_cursor_retry_and_cross_query_deduplication
```

The single mock-transport test reproduced the failure (1 failed in 0.14 s, pytest exit 1). Sanitized stack: `asyncio._make_self_pipe → socket.socketpair → csock.connect(loopback) → offline_network assertion`. A separate event-loop-only check observed a loopback target. This establishes the cause for the representative failure; it does not individually diagnose all 122 failures. The fixture was written for scoped tests. It blocks all connections, including Windows local IPC, when globally forced. Do not count the loopback attempt as provider traffic. H10 requires a platform-aware external-egress guard.

A further Windows diagnostic ran the same reversed module list under a process-local Python audit hook. A synthetic audit event self-checked the guard without making a network request. The hook permitted local addresses and rejected external connect, send and DNS audit events. After resetting the probe counter, **1,300 passed in 96.85 s, exit 0, with zero denied external events in the pytest process**. The hook did not cover newly launched interpreters or native libraries bypassing Python sockets. Whole-container egress isolation remains a separate F acceptance check.

### Delivery status checks

`git diff --check`, `git branch --show-current`, `git status --short`, `git diff --exit-code` and `git diff --cached --exit-code` each returned 0. Branch: `feature/final-hardening`. Only the four new FINAL audit documents were untracked. Their Markdown links, final newlines, trailing whitespace and fenced-block pairing were checked separately because Git's normal diff does not include untracked files.
