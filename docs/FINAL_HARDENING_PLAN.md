# Final hardening and delivery plan

Baseline: `feature/final-hardening` at `3e48f2c747c0c062d17e5403a465f6d13bf223ae`. This is a proposed work sequence. Only the audit documents were produced in phase A. Phase letters below are assignments for the subsequent work. The release gate concerns the named research service as well as the default application. Keep the legacy default and all historical academic results.

### Preserve the historical environment first

Two checks have different meanings. The original verifier reads the pinned archive and development report. The revised verifier recomputes current source, fixtures, runtime and historical fingerprints and compares the comparison report. Editing any current source file can therefore invalidate revised verification *even if the ranking mathematics is unchanged*. Adding a new Python module under src also changes the inventory. Never republish a historical manifest to incorporate a delivery fix.

| Binding | Exact scope or authoritative index | Restore and verify |
|---|---|---|
| Original 1.1.0 | `configs/quality_freeze.json → state.files`: 137 entries (128 Python under src plus nine named inputs below). Original development report hash, training and model IDs, protocol, runtime, weights, RRF, original selection and metrics. | `study.verify_archive` checks the original manifest pin, normalizes CRLF in archived members, verifies file digests and the development report. The original command does not certify the current application tree or measure performance. |
| Revised 1.2.0 | `configs/quality_freeze_15b1.json → state.files`: 141 entries, comprising the complete 131-file current Python source tree plus ten named inputs. `freeze.state` dynamically enumerates that tree. Parent manifest, component versions, guardrails, model resources, selected weights, comparison-report hash and data fingerprints are verified. | Preserve the exact audited revision in a separate checkout, including Git attributes, dependency versions and approved artifacts. Run the revised verifier there after working sources diverge. |
| Nine named bindings common to both lists | `configs/{skills_taxonomy,job_roles,quality_protocol}.json`, `scripts/evaluate_model_quality.py`, `tests/fixtures/tfidf/training.json`, `docs/{EVALUATION_ANNOTATION_GUIDE,EVALUATION_PROTOCOL}.md`, `tests/fixtures/quality/{development,annotations}.json`. Revised also binds `tests/fixtures/quality/diagnostics-1.2.json`. | Compare to the manifests' actual path-to-hash maps. The hybrid historical fingerprint routine also checks `tests/fixtures/tfidf/{training,evaluation}.json` and `tests/fixtures/hybrid/development.json`, including raw working-copy fingerprints and canonical line-ending expectations. |
| Runtime | Python 3.11.9, NumPy 2.4.6, SciPy 1.17.1, scikit-learn 1.9.1, torch 2.15.0+cpu, transformers 4.57.6, sentence-transformers 5.7.0, Pydantic 2.14.3, safetensors 0.8.0. | Preserve OS, interpreter and installed distributions or matching offline installation media. Ordinary CI installs version ranges and deliberately omits the embedding stack. It cannot attest to a historical runtime. |
| Owner-managed resources outside Git | `artifacts/model-evaluation/{original-1.1.0-source.zip,development.json,development-15b1.json}`, approved TF-IDF JSON under `artifacts/tfidf/`, E5 manifest/files under `artifacts/embeddings/models/<revision>/`, private frozen package, review provenance, both variants, existing result envelope and companion outputs. | `scripts/exploratory/inputs.py` and `profiles.resources` pin package/ZIP/model resources, check safe paths, parse manifests and validate the installed model. `result.verify` reads and verifies previously published predictions without scoring. |
| Unbound delivery surface | Four new documents, README, setup guide, ordinary tests, CI workflow, .gitignore and pyproject are outside both source-file lists. Dependency declarations can still indirectly change the bound runtime. | Prefer correcting tests/docs outside historical inputs. A bound production fix belongs in a separately identified production revision verified against new regression cases. Retain the exact historical application/environment separately. |

**Digest anchors**

| Object | SHA-256 |
|---|---|
| Original manifest | `019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0` |
| Revised manifest | `cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38` |
| Existing result file, raw bytes | `f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f` |
| Historical ZIP, raw bytes | `06b88be90c3cb1e499614d9ff11fc16b10b0f1f26c3e14d108e6a8d95a79f594` |
| Approved TF-IDF JSON, raw bytes | `5925f3e3a25bf689c7915565212fb34a472ea2b52986030b31b0222191566079` |
| E5 local manifest, raw bytes | `d660a8efa3b494abce17458df5507797c0d7a2e57f0b177503ac4568e33e53ed` |

Before a bound edit, the owner should retain two access-controlled copies of the historical checkout and private resources, including the original byte representation, immutable revision, environment inventory and checksums. Keep the owner root and recovery keys outside Git. Restore into an isolated directory without writable links back to originals. Verify the three anchors and authoritative commands before accepting the restore. Record aggregate pass/fail and software versions only. A virtual environment copied to a different absolute path is insufficient evidence of restoration. An operational SQLite file is unnecessary for the frozen evaluation. Do not copy a running database without a consistent, authorized backup. Backup existence and recovery on another machine were not established by this audit.

### Ordered phases

| Order | Proposed scope and issue IDs | Likely files | Exit criteria |
|---|---|---|---|
| **16-B · Security and privacy** | Establish historical restore first. Resolve upload policy H02. Characterize H04 with benign near-limit inputs and H08 with a dated advisory review. Test process/session privacy and outbound request boundaries without sending a live request. | `config.py`, `parsing/{limits,validation,pdf_parser,service}.py`, `services/candidate.py`, `ui/app.py`, `.env.example`, `.streamlit/config.toml`, parser/privacy tests. | Effective displayed and enforced limit agrees, default remains bounded, parser failures return safe codes, a second session cannot see candidate data, candidate markers absent from logs, requests and persisted cache. Document measured native bounds and advisory dispositions, including remaining uncertainty. |
| **16-C · Correctness and service reliability** | Close H01 on the named 1.1.0 path. Resolve H03 without using labels to fit or score. Retest sparse evidence, mode selection, pool changes, stale observations and concurrent requests. | `services/resources.py`, training-corpus loader, `matching/evaluation.py`, tests for resource and recommendation pipelines. | Named default vectors match manifests; explicit research overrides have clear provenance. Cold and loaded lexical paths identify their resources. Removing evaluation cases in an isolated copy does not prevent using the approved corpus. No real-model retraining or change to frozen results. |
| **16-D · Browser reliability and accessibility** | Handle H05, validate eight pages in both languages against the prioritized browser matrix. Exercise freshness during a long-lived session, reset, switch, editing and consent. | `services/candidate.py`, `ui/{app,i18n,session,resources,results}.py`, browser harness and UI tests. | A scanned document offers the correct recovery in TR/EN, keyboard-only completion and focus recovery work, no cross-session result survives clearing, no clipped actionable content at specified widths. Evidence uses synthetic inputs. |
| **16-E · Performance characterization** | Address H07 by measuring actual bottlenecks after B/C stabilize. Keep functional output and validity checks invariant. | Existing `scripts/benchmark_storage.py`, `benchmark_hybrid.py`, `check_recommendations.py`, service stage timings and temporary databases. | Record cold/warm/restart and concurrent comparisons with pool, hit count, backend and memory. Decide from measurements whether any optimization is necessary. Do not equate vector-preparation speed with total latency. |
| **16-F · Clean installation and reproducibility** | H06 private restore portability, H09 portable hygiene, H10 offline test protection; follow up H08 if a dependency change is separately authorized. Reconcile current README/SETUP with CI. | `scripts/exploratory/inputs.py` or separate owner restore tooling, setup docs, .gitignore, CI/test infrastructure; freeze-aware changes only. | Clean Python 3.11 Linux/Windows checkouts install documented extras, pass collection/tests/lint/pip, show correct missing-model and empty-storage states, complete test-encoder demo with no secrets, private files or external requests. Restore and verify historical artifacts separately. |
| **16-G · Delivery closeout** | No new functionality. Reconcile H01–H10 dispositions, dated documentation, academic statements and validation limitations. | README, release/audit records and setup guidance outside frozen protocols. | No open delivery blocker, unverified controls clearly disclosed, evidence for agreed deployment target, clean scope and privacy review, correct legacy default and negative results preserved. Record remote CI only if observed. |

### Verification commands and phase gates

Use the project interpreter in a checkout root. Each exit code matters. For B target `python -m pytest -q tests/unit/test_resume_validation.py tests/unit/test_pdf_parser.py tests/unit/test_docx_parser.py tests/integration/test_recommendation_pipeline.py`. For C target `python -m pytest -q tests/integration/test_experimental_profile.py tests/integration/test_storage_status_renewal.py tests/unit/hybrid tests/unit/matching`. For D run `python -m pytest -q tests/integration/test_streamlit_app.py tests/unit/ui`, then the real-browser procedure in STREAMLIT_UI using only a temporary source and synthetic documents. For E use the scenario design in [the matrix](FINAL_TEST_MATRIX.md), capturing wall time and memory outside the application as well as its internal stage counters.

For each changed production revision run:

```sh
python -m pytest --collect-only -q
python -m pytest -q
python -m ruff check .
python -m pip check
git diff --check
git status --short
```

For F provision an empty virtual environment per OS, install `python -m pip install -e ".[dev,baseline,evaluation]"`, disconnect external networking, then run those gates. Verify startup with `python -m streamlit run app.py --server.address 127.0.0.1` and the test-encoder demo. Install the documented embeddings group only in a separate environment for the explicitly authorized local-real-model path. Missing optional model files must produce setup guidance. Capture Python version, package versions, branch, artifact provenance and actual results per target. Never copy ignored data to make ordinary CI pass.

For every freeze-impacting phase run these **in the preserved historical reproduction environment**, separately from current production tests:

```sh
python -B scripts/evaluate_model_quality.py verify-original
python -B scripts/evaluate_model_quality.py verify --manifest configs/quality_freeze_15b1.json
python -B scripts/evaluate_exploratory.py verify
```

Compare the stored result's raw SHA-256 separately. Refuse a mismatched restore. A new working revision is allowed to have a different source fingerprint and must not be represented as the old experiment. No phase in this plan calls for rerunning private scoring.

### Exclusions

No extra provider, permission change, model download/training, reference relabeling, weight optimization, model selection, OCR implementation, UI redesign, cloud deployment, new benchmark claims or historical result replacement is part of the audit. A confirmed advisory or measured resource problem may justify a separately scoped correction. Pure refactoring, worker parallelism and cache changes need evidence and regression protection first.

### File-level freeze impact lookup

Every name below is relative to the given directory. The two manifests are authoritative for exact per-file hashes. Across the captures, 4 paths were added and 14 shared paths changed content. An unchanged entry is still bound.

| Directory | Same hash in both | Bound in both, different hash | Revised only |
|---|---|---|---|
| `configs` | `job_roles.json`, `quality_protocol.json`, `skills_taxonomy.json` | — | — |
| `docs` | — | `EVALUATION_ANNOTATION_GUIDE.md`, `EVALUATION_PROTOCOL.md` | — |
| `scripts` | — | `evaluate_model_quality.py` | — |
| `src/careermatch` | `__init__.py`, `config.py`, `schemas.py` | — | — |
| `src/careermatch/contracts` | `__init__.py`, `base.py`, `enums.py`, `identity.py`, `models.py`, `validation.py` | — | — |
| `src/careermatch/data` | `__init__.py`, `acquire.py`, `audit.py`, `cli.py`, `embeddings.py`, `loader.py`, `privacy.py`, `reporting.py` | — | — |
| `src/careermatch/evaluation` | `__init__.py`, `operational.py`, `reporting.py` | `annotations.py`, `experiment.py`, `extraction.py`, `freeze.py`, `protocol.py`, `reference.py` | `holdout.py`, `study.py` |
| `src/careermatch/matching` | `__init__.py`, `corpus.py`, `evaluation.py`, `exceptions.py`, `metrics.py`, `models.py`, `persistence.py`, `preprocessing.py`, `ranking.py`, `tfidf_baseline.py` | — | — |
| `src/careermatch/matching/embeddings` | `__init__.py`, `acquisition.py`, `backend.py`, `cache.py`, `chunking.py`, `config.py`, `encoder.py`, `evaluation.py`, `exceptions.py`, `model_loader.py`, `models.py`, `preprocessing.py`, `ranking.py`, `validation.py` | — | — |
| `src/careermatch/matching/hybrid` | `__init__.py`, `config.py`, `evaluation.py`, `evidence.py`, `explanations.py`, `fusion.py`, `models.py`, `ranking.py`, `scoring.py` | `enhanced.py`, `requirements.py` | `revised.py` |
| `src/careermatch/parsing` | `__init__.py`, `docx_parser.py`, `exceptions.py`, `limits.py`, `models.py`, `normalization.py`, `pdf_parser.py`, `service.py`, `validation.py` | — | — |
| `src/careermatch/planning` | `__init__.py`, `exceptions.py`, `filters.py`, `models.py`, `profile.py`, `query_builder.py`, `query_optimizer.py`, `role_catalog.py`, `role_suggester.py`, `service.py`, `validation.py` | — | — |
| `src/careermatch/providers` | `__init__.py`, `adapters.py`, `config.py`, `http.py`, `models.py`, `normalization.py`, `records.py`, `selection.py`, `service.py` | — | — |
| `src/careermatch/providers/jobicy` | `__init__.py`, `adapter.py`, `config.py`, `eligibility.py`, `models.py`, `normalizer.py` | — | — |
| `src/careermatch/services` | `__init__.py`, `candidate.py`, `models.py`, `pool.py` | `recommendation.py`, `resources.py` | — |
| `src/careermatch/skills` | `__init__.py`, `context.py`, `evaluation.py`, `evidence.py`, `exceptions.py`, `matching.py`, `models.py`, `normalization.py`, `service.py`, `taxonomy.py` | `extractor.py` | — |
| `src/careermatch/storage` | `__init__.py`, `database.py`, `embedding_cache.py`, `freshness.py`, `maintenance.py`, `policy.py`, `repository.py`, `sync.py` | — | — |
| `src/careermatch/ui` | `__init__.py`, `app.py`, `i18n.py`, `presentation.py`, `resources.py`, `results.py`, `session.py` | — | — |
| `tests/fixtures/quality` | `annotations.json`, `development.json` | — | `diagnostics-1.2.json` |
| `tests/fixtures/tfidf` | `training.json` | — | — |
