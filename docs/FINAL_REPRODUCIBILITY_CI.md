# Installation, reproducibility and CI evidence

Run these commands from a Git checkout. The supported delivery scenario uses a local Python 3.11 environment and a loopback-only Streamlit server. The measured Windows interpreter was the project venv's Scripts/python.exe, CPython 3.11.9, on build 26200. The Linux disposable image ran CPython 3.11.18 on a case-sensitive Debian Bookworm filesystem. At the opening inventory the Windows disk had 322,625,531,904 bytes free. Windows reported 16,437,140 KiB visible memory and 509,104 KiB free during the concurrent installation and verification work. The latter is a point-in-time value under load.

## From a new clone

```powershell
git clone https://github.com/BeyzaBirben/CareerMatch-AI.git
cd CareerMatch-AI
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --index-url https://pypi.org/simple pip==26.3 setuptools==84.2.1 wheel
python -m pip install -c constraints/lexical.txt -e ".[dev,baseline,evaluation]"
python -m pip check
python -m streamlit run app.py --server.address 127.0.0.1
```

Use the checkout containing these changes. On Linux create the venv with `python3.11 -m venv .venv` and activate it with `. .venv/bin/activate`. Core-only users can install `python -m pip install -e .` for Overview and document analysis. Opening Overview requires neither weights nor a provider request. For an isolated synthetic demo run `python scripts/check_recommendations.py --demo --verify-equivalence --language tr`. Both language codes, en and tr, are accepted.

### Approved local CPU runtime

Use a **separate environment**, bootstrap the tools as above and install Torch's reviewed CPU build before resolving the embeddings extra. Keep the source checkout available for application scripts, configuration and the public synthetic training fixture. The distribution alone is insufficient for the full demo.

```powershell
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
python -m pip install --index-url https://pypi.org/simple -c constraints/windows-cpu-py311.txt -e ".[baseline,embeddings]"
python -m pip check
python scripts/download_embedding_model.py
python scripts/smoke_embedding_model.py
python scripts/check_recommendations.py --demo --real-model --verify-equivalence --language en
python scripts/check_recommendations.py --demo --real-model --verify-equivalence --language tr
```

The download is an explicit operator step for `intfloat/multilingual-e5-small` at `614241f622f53c4eeff9890bdc4f31cfecc418b3`. For this audit local copies were available. The loader verified the manifest, file set and architecture before offline use. An unavailable model produces a typed service outcome. Restore the reviewed files via the explicit acquisition command and repeat the demo. A missing lexical artifact triggers training exclusively on the approved shipped training corpus. A mismatched artifact or numerical runtime requires restoration of compatible versions and data. Expected lexical model ID is `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`. Restore a known artifact only after verifying its identity. Never fit on candidate or evaluation inputs to repair a mismatch.

The lexical constraints pin three numerical libraries. The CPU constraints additionally select model, tokenizer, serialization and Pydantic versions. These are tested installation constraints with transitive dependencies still resolved by pip. They carry neither wheel hashes nor a full platform lock. Core and quality installations resolve newer dependencies within declared ranges. See the [actual version matrix](FINAL_DEPENDENCY_SECURITY.md).

### Synthetic model compatibility experiment

For the candidate, install the same base application and CPU Torch in a separate Python 3.11 environment. Do not request the approved embeddings extra for this experiment. Its Transformers and Hub upper bounds intentionally describe the production configuration.

```powershell
python -m pip install -c constraints/lexical.txt -e .
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
python -m pip install -c constraints/lexical.txt transformers==5.10.0 huggingface-hub==1.33.0 tokenizers==0.22.2 sentence-transformers==5.7.0 safetensors==0.8.0 pydantic==2.14.3 sentencepiece==0.2.3
python -m pip check
```

In each environment, from the corresponding trusted checkout with the approved local assets, run the following commands into a fresh ignored directory. Use a different output directory per runtime. The fixed clock, identical passage pair and long query are defined in the script. Compare the chunk text and token lists, complete job order and recommendation fields exactly. Compare vectors and cosines with zero relative tolerance and 0.00001 absolute tolerance. Record the distinct identity and version fields independently.

```powershell
mkdir artifacts/comparison
python scripts/check_model_compatibility.py semantic artifacts/comparison/semantic.json
python scripts/check_model_compatibility.py en artifacts/comparison/en.json
python scripts/check_model_compatibility.py tr artifacts/comparison/tr.json
```

## Validation matrix

| Configuration | Verification and result |
|---|---|
| A · Windows core | Initial editable installation and pip check passed. Import of the real UI raised ModuleNotFoundError for scipy. With the lexical imports declared in core, editable install, pip check, Settings, both parser imports and Streamlit AppTest of app.py passed. No heavy model module loaded, no external denial and no local database appeared. |
| B · Windows lightweight | Python 3.11.9 in a new venv with editable dev,baseline,evaluation, separate coverage tooling, no Torch or Transformers. Pure version-controlled-source snapshot plus untracked phase source, no model files, private inputs or operational data. 1,350 collected and 1,350 passed with the loopback-aware guard. |
| B · Linux lightweight | Python 3.11.18 in a new venv in a Debian image. No host venv, credentials, Git history, models or operational database were mounted. Build installed the same test extras. Ruff and pip check passed. 1,350 collected and 1,350 passed under Docker network none, including normal loopback and mocked HTTP flows. |
| C · Windows approved CPU | Official CPU wheel and constrained editable install passed pip check. Verified E5 loaded locally. Both languages returned three complete items and cache-hit/forced-recompute equivalence. Active environment separately passed both real-encoder demo commands and five targeted lexical initialization and recovery tests. |
| D · Windows reporting | Clean B environment with evaluation extra, Agg backend and mocked/synthetic inputs. The exploratory CLI self-test passed 28 tests including 12 SVG charts paired with PNGs. The authoritative historical verify command authenticated the existing private result separately. |
| C · Linux approved CPU | Exact numerical and model packages installed from PyPI and the official Torch CPU index. Local weights mounted read-only, Docker network none, 3 GiB container limit. Semantic probe and both bilingual hybrid demos passed; all model inputs stayed local. This establishes execution on Linux. The near-tie ordering qualification below applies. |

**Failures retained.** The first clean Windows and Linux tests each yielded 1 failed and 1,349 passed. The assertion runs git check-ignore against the real ignore policy. Source copies had no Git directory. Initializing an empty Git repository in each temporary copy restored the CI checkout precondition. Tests and assertions remained intact. An initial Docker stdin build misinterpreted its archive as Dockerfile text and failed before installing packages. A conventional sanitized build context succeeded. The first portable verifier used a raw hash for the original manifest and correctly refused that input. Applying its historical CRLF normalization to that manifest alone resolved the discrepancy. The revised manifest and result remain raw digest checks.

**Linux versus Windows CPU.** The three overlapping Turkish query chunks and all English passage token IDs matched exactly. The maximum absolute vector difference was 5.22e-8, and maximum cosine difference aligned by job ID was 3.41e-8. The identical-text pair produced distinct raw cosines in each run. Windows ranked a then b, Linux b then a. Consequently the strict exact-order criterion fails across platforms for this near tie, even though both numerical comparisons meet 1e-5. The identity fallback applies only at exactly equal scores. Both hybrid demos retained the full three-item order and all categorical evidence. Maximum recommendation-field differences were 3.74e-8 (EN) and 2.19e-8 (TR), entirely in semantic retrieval values. The semantic dependency fingerprint was the same on both hosts. Keep persistent caches local; do not mix physical runtime results across platforms. The controlled Windows 4.57.6/5.10.0 comparison is a separate experiment.

The suite exercised Unicode/Turkish text, filesystem paths, temporary database transactions, concurrent resources, atomic report publication, privacy, cleanup, stale observations and loopback on both platforms. Portable ignore behavior requires Git. Browser automation was covered in 16-D. This phase changed installation and test infrastructure. Functional model and parser limits are discussed in the [release decision](FINAL_RELEASE_READINESS.md).

## CI and offline boundary

The quality workflow runs on pushes and pull requests on Ubuntu and Windows with Python 3.11, read-only contents permission and a 15-minute job timeout. Its pip cache depends on pyproject.toml and the lexical constraints. Installation retains the evaluation extra needed at collection and installs the reviewed bootstrap tooling. Both jobs run pip check, Ruff, guarded collection and guarded tests. Actions versions were retained. The separate real-model workflow still requires workflow_dispatch and explicitly acquires the model. This phase ran the commands locally. Remote GitHub Actions status for these unstaged changes is unavailable.

```text
python -m pip check
python -m ruff check .
python -m scripts.run_offline_tests --collect-only -q
python -m scripts.run_offline_tests -q
python scripts/evaluate_exploratory.py self-test
```

The launcher installs a test-scoped Python audit hook through sitecustomize before pytest imports. Standard child interpreters inherit it. It permits loopback and local IPC, tests a real loopback listener, and checks denial of two synthetic external audit events before collection. The shared temporary log records only audit event names. Any denial during the suite fails the command, even when caught inside a child. A dedicated negative test passed its own pytest assertion on both systems but the launcher exited 1 on both after observing exactly one child denial. Actual lightweight suites recorded zero. Python ignoring site initialization, isolated interpreters, native calls and non-Python programs are outside the hook's guarantee. The Linux local run additionally used Docker's network namespace across the entire process tree. The hosted matrix uses the Python guard.

To reproduce the Linux lightweight boundary, create an image from python:3.11-bookworm containing the source and the same bootstrap and quality install commands. Run `docker run --rm --network none IMAGE sh -ec 'git init -q && python -m scripts.run_offline_tests -q'` from the image's project workdir. Keep private files and host environments outside its build context.

## Historical reproduction

Supply the exact preserved **interpreter**, detached **checkout**, **input package** and **published result directory**. Authenticate their origin against the owner's recovery inventory before running code. The historical verifier checks its pinned package allowlist, artifacts and frozen implementation. The new script checks the original normalized manifest hash, revised raw hash, and published result hash, verifies 12 module origins, then calls the historical verify function. It never selects a scoring command.

```powershell
& $historicalPython -I -B $activeVerifier --checkout $historicalCheckout --package $restoredInputs --result $restoredResult
```

Here $activeVerifier identifies scripts/verify_restored_result.py in the active checkout. The other arguments identify owner-controlled copies. Passage of the four original commands is tracked separately. The additional wrapper accepted a third temporary restore in an owner-restricted directory. Appending one byte to its result copy caused exit 1. The final wrapper also refused an indirect path containing a parent traversal and preserved the historical direct-path checks. Under isolated imports the installed inventory contained 81 unique name/version pairs; the recovery inventory includes a second copy of the project metadata entry. Every unique pair and each of the twelve recorded module files matched. The temporary copies shared a physical disk. Physical backup, restoration on another machine and cross-platform reproduction of private scientific results require separate owner work. [Recovery inventory and four original commands](HISTORICAL_REPRODUCIBILITY.md)

## Coverage

Coverage.py 7.18.0 measured only src/careermatch with branch tracing in the clean Windows lightweight environment. The wrapper's parent runs no application code and warned that it collected no data. Combining child measurements produced nonempty per-module results across 131 files. The guard verified zero external attempts. The percentage for statements and the percentage for branches use their separate denominators. Excluded lines follow coverage.py's standard handling. The suite used mocked encoders. The dedicated real E5 experiments above are independent evidence.

For reproduction, install coverage==7.18.0 into the disposable quality venv. In an ignored artifacts/coverage directory save a coverage.rc with the following contents. Run from the project root.

```ini
[run]
branch = True
source = src/careermatch
parallel = True
patch = subprocess
```

```powershell
$env:COVERAGE_RCFILE = (Resolve-Path artifacts/coverage/coverage.rc).Path
$env:COVERAGE_FILE = (Join-Path (Resolve-Path artifacts/coverage).Path '.coverage')
python -m coverage run -m scripts.run_offline_tests -q
python -m coverage combine artifacts/coverage
python -m coverage json -o artifacts/coverage/coverage.json
```

| Area | Statements hit | Missed | Statement % | Branches hit | Missed | Branch % |
|---|---:|---:|---:|---:|---:|---:|
| **All production source** | 8304 | 862 | 90.60% | 2187 | 449 | 82.97% |
| __init__.py | 1 | 0 | 100.00% | 0 | 0 | — |
| config.py | 12 | 0 | 100.00% | 0 | 0 | — |
| contracts | 390 | 10 | 97.50% | 82 | 8 | 91.11% |
| data | 467 | 40 | 92.11% | 144 | 22 | 86.75% |
| evaluation | 742 | 302 | 71.07% | 176 | 112 | 61.11% |
| matching | 550 | 21 | 96.32% | 112 | 10 | 91.80% |
| matching/embeddings | 698 | 130 | 84.30% | 164 | 44 | 78.85% |
| matching/hybrid | 948 | 102 | 90.29% | 315 | 65 | 82.89% |
| parsing | 494 | 42 | 92.16% | 159 | 31 | 83.68% |
| planning | 650 | 26 | 96.15% | 174 | 24 | 87.88% |
| providers | 1242 | 60 | 95.39% | 336 | 56 | 85.71% |
| schemas.py | 4 | 0 | 100.00% | 0 | 0 | — |
| services | 417 | 16 | 96.30% | 72 | 8 | 90.00% |
| skills | 447 | 53 | 89.40% | 123 | 23 | 84.25% |
| storage | 632 | 35 | 94.75% | 145 | 25 | 85.29% |
| ui | 610 | 25 | 96.06% | 185 | 21 | 89.81% |

<details>
<summary>All 131 production modules, relative to src/careermatch</summary>

| Area | Statements hit | Missed | Statement % | Branches hit | Missed | Branch % |
|---|---:|---:|---:|---:|---:|---:|
| __init__.py | 1 | 0 | 100.00% | 0 | 0 | — |
| config.py | 12 | 0 | 100.00% | 0 | 0 | — |
| contracts/__init__.py | 0 | 0 | 100.00% | 0 | 0 | — |
| contracts/base.py | 48 | 0 | 100.00% | 4 | 0 | 100.00% |
| contracts/enums.py | 42 | 0 | 100.00% | 0 | 0 | — |
| contracts/identity.py | 16 | 3 | 84.21% | 3 | 1 | 75.00% |
| contracts/models.py | 179 | 0 | 100.00% | 36 | 0 | 100.00% |
| contracts/validation.py | 105 | 7 | 93.75% | 39 | 7 | 84.78% |
| data/__init__.py | 0 | 0 | 100.00% | 0 | 0 | — |
| data/acquire.py | 71 | 22 | 76.34% | 23 | 7 | 76.67% |
| data/audit.py | 181 | 4 | 97.84% | 61 | 3 | 95.31% |
| data/cli.py | 43 | 5 | 89.58% | 13 | 5 | 72.22% |
| data/embeddings.py | 62 | 5 | 92.54% | 21 | 3 | 87.50% |
| data/loader.py | 66 | 4 | 94.29% | 18 | 4 | 81.82% |
| data/privacy.py | 22 | 0 | 100.00% | 4 | 0 | 100.00% |
| data/reporting.py | 22 | 0 | 100.00% | 4 | 0 | 100.00% |
| evaluation/__init__.py | 0 | 0 | 100.00% | 0 | 0 | — |
| evaluation/annotations.py | 85 | 2 | 97.70% | 34 | 2 | 94.44% |
| evaluation/experiment.py | 132 | 38 | 77.65% | 36 | 18 | 66.67% |
| evaluation/extraction.py | 71 | 2 | 97.26% | 26 | 2 | 92.86% |
| evaluation/freeze.py | 50 | 26 | 65.79% | 10 | 18 | 35.71% |
| evaluation/holdout.py | 192 | 7 | 96.48% | 30 | 8 | 78.95% |
| evaluation/operational.py | 18 | 28 | 39.13% | 0 | 8 | 0.00% |
| evaluation/protocol.py | 103 | 3 | 97.17% | 31 | 3 | 91.18% |
| evaluation/reference.py | 40 | 29 | 57.97% | 3 | 9 | 25.00% |
| evaluation/reporting.py | 0 | 102 | 0.00% | 0 | 22 | 0.00% |
| evaluation/study.py | 51 | 65 | 43.97% | 6 | 22 | 21.43% |
| matching/__init__.py | 9 | 0 | 100.00% | 0 | 0 | — |
| matching/corpus.py | 58 | 2 | 96.67% | 16 | 0 | 100.00% |
| matching/embeddings/__init__.py | 7 | 0 | 100.00% | 0 | 0 | — |
| matching/embeddings/acquisition.py | 83 | 13 | 86.46% | 29 | 11 | 72.50% |
| matching/embeddings/backend.py | 9 | 0 | 100.00% | 0 | 0 | — |
| matching/embeddings/cache.py | 45 | 1 | 97.83% | 7 | 1 | 87.50% |
| matching/embeddings/chunking.py | 51 | 6 | 89.47% | 19 | 7 | 73.08% |
| matching/embeddings/config.py | 49 | 0 | 100.00% | 4 | 0 | 100.00% |
| matching/embeddings/encoder.py | 117 | 14 | 89.31% | 33 | 3 | 91.67% |
| matching/embeddings/evaluation.py | 105 | 23 | 82.03% | 37 | 5 | 88.10% |
| matching/embeddings/exceptions.py | 20 | 1 | 95.24% | 0 | 0 | — |
| matching/embeddings/model_loader.py | 50 | 7 | 87.72% | 7 | 1 | 87.50% |
| matching/embeddings/models.py | 37 | 1 | 97.37% | 1 | 1 | 50.00% |
| matching/embeddings/preprocessing.py | 22 | 0 | 100.00% | 6 | 0 | 100.00% |
| matching/embeddings/ranking.py | 61 | 3 | 95.31% | 19 | 1 | 95.00% |
| matching/embeddings/validation.py | 42 | 61 | 40.78% | 2 | 14 | 12.50% |
| matching/evaluation.py | 100 | 2 | 98.04% | 18 | 2 | 90.00% |
| matching/exceptions.py | 21 | 1 | 95.45% | 0 | 0 | — |
| matching/hybrid/__init__.py | 4 | 0 | 100.00% | 0 | 0 | — |
| matching/hybrid/config.py | 39 | 0 | 100.00% | 8 | 0 | 100.00% |
| matching/hybrid/enhanced.py | 116 | 12 | 90.62% | 40 | 12 | 76.92% |
| matching/hybrid/evaluation.py | 105 | 81 | 56.45% | 24 | 44 | 35.29% |
| matching/hybrid/evidence.py | 50 | 2 | 96.15% | 23 | 1 | 95.83% |
| matching/hybrid/explanations.py | 23 | 0 | 100.00% | 14 | 0 | 100.00% |
| matching/hybrid/fusion.py | 45 | 0 | 100.00% | 14 | 0 | 100.00% |
| matching/hybrid/models.py | 127 | 1 | 99.22% | 9 | 1 | 90.00% |
| matching/hybrid/ranking.py | 155 | 2 | 98.73% | 42 | 2 | 95.45% |
| matching/hybrid/requirements.py | 155 | 1 | 99.36% | 80 | 2 | 97.56% |
| matching/hybrid/revised.py | 57 | 2 | 96.61% | 24 | 2 | 92.31% |
| matching/hybrid/scoring.py | 72 | 1 | 98.63% | 37 | 1 | 97.37% |
| matching/metrics.py | 20 | 0 | 100.00% | 2 | 0 | 100.00% |
| matching/models.py | 67 | 1 | 98.53% | 3 | 1 | 75.00% |
| matching/persistence.py | 77 | 5 | 93.90% | 25 | 3 | 89.29% |
| matching/preprocessing.py | 27 | 0 | 100.00% | 8 | 0 | 100.00% |
| matching/ranking.py | 79 | 7 | 91.86% | 27 | 3 | 90.00% |
| matching/tfidf_baseline.py | 92 | 3 | 96.84% | 13 | 1 | 92.86% |
| parsing/__init__.py | 6 | 0 | 100.00% | 0 | 0 | — |
| parsing/docx_parser.py | 46 | 3 | 93.88% | 15 | 1 | 93.75% |
| parsing/exceptions.py | 42 | 0 | 100.00% | 0 | 0 | — |
| parsing/limits.py | 28 | 0 | 100.00% | 8 | 0 | 100.00% |
| parsing/models.py | 51 | 4 | 92.73% | 4 | 4 | 50.00% |
| parsing/normalization.py | 12 | 1 | 92.31% | 1 | 1 | 50.00% |
| parsing/pdf_parser.py | 96 | 5 | 95.05% | 27 | 5 | 84.38% |
| parsing/service.py | 32 | 8 | 80.00% | 8 | 4 | 66.67% |
| parsing/validation.py | 181 | 21 | 89.60% | 96 | 16 | 85.71% |
| planning/__init__.py | 8 | 0 | 100.00% | 0 | 0 | — |
| planning/exceptions.py | 17 | 0 | 100.00% | 0 | 0 | — |
| planning/filters.py | 24 | 1 | 96.00% | 5 | 1 | 83.33% |
| planning/models.py | 147 | 7 | 95.45% | 9 | 7 | 56.25% |
| planning/profile.py | 104 | 3 | 97.20% | 40 | 2 | 95.24% |
| planning/query_builder.py | 104 | 7 | 93.69% | 38 | 6 | 86.36% |
| planning/query_optimizer.py | 16 | 0 | 100.00% | 2 | 0 | 100.00% |
| planning/role_catalog.py | 148 | 4 | 97.37% | 58 | 4 | 93.55% |
| planning/role_suggester.py | 31 | 2 | 93.94% | 8 | 2 | 80.00% |
| planning/service.py | 29 | 2 | 93.55% | 4 | 2 | 66.67% |
| planning/validation.py | 22 | 0 | 100.00% | 10 | 0 | 100.00% |
| providers/__init__.py | 7 | 0 | 100.00% | 0 | 0 | — |
| providers/adapters.py | 120 | 3 | 97.56% | 46 | 2 | 95.83% |
| providers/config.py | 71 | 4 | 94.67% | 14 | 2 | 87.50% |
| providers/http.py | 178 | 13 | 93.19% | 54 | 8 | 87.10% |
| providers/jobicy/__init__.py | 0 | 0 | 100.00% | 0 | 0 | — |
| providers/jobicy/adapter.py | 130 | 10 | 92.86% | 35 | 9 | 79.55% |
| providers/jobicy/config.py | 46 | 3 | 93.88% | 1 | 1 | 50.00% |
| providers/jobicy/eligibility.py | 42 | 3 | 93.33% | 19 | 3 | 86.36% |
| providers/jobicy/models.py | 142 | 3 | 97.93% | 6 | 2 | 75.00% |
| providers/jobicy/normalizer.py | 60 | 5 | 92.31% | 19 | 3 | 86.36% |
| providers/models.py | 70 | 0 | 100.00% | 0 | 0 | — |
| providers/normalization.py | 109 | 0 | 100.00% | 45 | 3 | 93.75% |
| providers/records.py | 74 | 5 | 93.67% | 29 | 7 | 80.56% |
| providers/selection.py | 55 | 1 | 98.21% | 27 | 3 | 90.00% |
| providers/service.py | 138 | 10 | 93.24% | 41 | 13 | 75.93% |
| schemas.py | 4 | 0 | 100.00% | 0 | 0 | — |
| services/__init__.py | 5 | 0 | 100.00% | 0 | 0 | — |
| services/candidate.py | 27 | 1 | 96.43% | 1 | 1 | 50.00% |
| services/models.py | 92 | 0 | 100.00% | 0 | 0 | — |
| services/pool.py | 60 | 1 | 98.36% | 13 | 1 | 92.86% |
| services/recommendation.py | 156 | 14 | 91.76% | 36 | 6 | 85.71% |
| services/resources.py | 77 | 0 | 100.00% | 22 | 0 | 100.00% |
| skills/__init__.py | 7 | 0 | 100.00% | 0 | 0 | — |
| skills/context.py | 84 | 0 | 100.00% | 31 | 1 | 96.88% |
| skills/evaluation.py | 38 | 32 | 54.29% | 5 | 9 | 35.71% |
| skills/evidence.py | 6 | 0 | 100.00% | 2 | 0 | 100.00% |
| skills/exceptions.py | 18 | 1 | 94.74% | 0 | 0 | — |
| skills/extractor.py | 42 | 1 | 97.67% | 17 | 1 | 94.44% |
| skills/matching.py | 38 | 1 | 97.44% | 13 | 1 | 92.86% |
| skills/models.py | 51 | 2 | 96.23% | 2 | 2 | 50.00% |
| skills/normalization.py | 33 | 1 | 97.06% | 13 | 1 | 92.86% |
| skills/service.py | 32 | 7 | 82.05% | 1 | 1 | 50.00% |
| skills/taxonomy.py | 98 | 8 | 92.45% | 39 | 7 | 84.78% |
| storage/__init__.py | 0 | 0 | 100.00% | 0 | 0 | — |
| storage/database.py | 94 | 4 | 95.92% | 16 | 4 | 80.00% |
| storage/embedding_cache.py | 114 | 7 | 94.21% | 34 | 8 | 80.95% |
| storage/freshness.py | 23 | 3 | 88.46% | 3 | 1 | 75.00% |
| storage/maintenance.py | 48 | 1 | 97.96% | 11 | 1 | 91.67% |
| storage/policy.py | 12 | 0 | 100.00% | 2 | 0 | 100.00% |
| storage/repository.py | 218 | 5 | 97.76% | 55 | 7 | 88.71% |
| storage/sync.py | 123 | 15 | 89.13% | 24 | 4 | 85.71% |
| ui/__init__.py | 0 | 0 | 100.00% | 0 | 0 | — |
| ui/app.py | 264 | 9 | 96.70% | 80 | 8 | 90.91% |
| ui/i18n.py | 6 | 0 | 100.00% | 0 | 0 | — |
| ui/presentation.py | 12 | 0 | 100.00% | 2 | 0 | 100.00% |
| ui/resources.py | 32 | 3 | 91.43% | 5 | 3 | 62.50% |
| ui/results.py | 241 | 12 | 95.26% | 81 | 7 | 92.05% |
| ui/session.py | 55 | 1 | 98.21% | 17 | 3 | 85.00% |

</details>

## Uncovered branches worth tracking

* **Candidate privacy and invalid input.** The unsupported candidate presentation language and several early filename and archive-format rejection paths were unvisited. UI session re-entry while busy was also missed. Covered synthetic privacy tests exercise safe errors and candidate state replacement. These gaps limit claims about every recovery transition.
* **Permission and staleness.** Storage policy itself has no missed branches, but the cache paths for mismatched provenance and an incomplete permitted job set were unvisited. Freshness handling for a future-dated observation was missed.
* **Initialization and recovery.** The fallback for the older real model dimension API and failure to activate SQLite WAL were missed. The clean lightweight run cannot substitute for real local inference.
* **Cache and concurrency.** Invalid encoder keys, duplicate batch identities and a final recommendation snapshot version-change branch remain incomplete in this coverage run. A passing short concurrency wave does not exercise every possible interleaving.

There is no new coverage threshold. Inspect the individual missing branch pairs with `coverage json` after a full clean run. Empty marker modules can contain zero statements or zero branch opportunities.

## Final integrity and execution record

The work began at feature/final-hardening, HEAD 3e48f2c747c0c062d17e5403a465f6d13bf223ae, with 22 tracked modifications and 18 untracked files from earlier phases and an empty index. Graphify generated files remain local. Active changes preserve the ranking defaults and math. Both copies of all 22 model files, all eight private package files and all 40 published result-tree files matched the recovery inventory. All 310 preserved tracked files matched. Runtime inventory and twelve module origins checked out. The active lexical corpus, ranking configuration, normalized original manifest, raw revised manifest and published result were checked independently of numerical comparisons.

| Historical command | Before exit / seconds | After exit / seconds |
|---|---|---|
| verify-original | 0 / 6.12 | 0 / 12.28 |
| verify revision | 0 / 6.08 | 0 / 9.72 |
| verify existing result | 0 / 21.86 | 0 / 50.39 |
| verify restored private resources | 0 / 24.03 | 0 / 46.95 |

Original normalized SHA-256 `019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0`; revised raw `cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38`; result raw `f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f`. The original CRLF-encoded Windows file also matched its raw recovery digest `836d3e0ec5d38298f0c44f47d6fce231b8b2fffb17107f42ef95a03b7f4fe21a`. git ls-files --eol reported LF in the index and worktree for the revised manifest.

The private local evidence directory contains the raw logs. The following table reports measured outer elapsed seconds and actual exit status for recorded commands, including initial failures and expected refusals. “Install” entries include elapsed builder or resolver time. A successful test collection reported 1,350 tests. Both guarded suites reported zero denied external events. The five targeted lexical/recovery tests and 28 synthetic reporting tests are subsets of the suite.

| Recorded operation | Exit | Wall seconds |
|---|---:|---:|
| active-lexical-recovery | 0 | 11.55 |
| active-model-en | 0 | 59.67 |
| active-model-tr | 0 | 22.97 |
| candidate-install | 0 | 163.88 |
| candidate-model-check | 0 | 1.08 |
| candidate-model-install | 0 | 91.36 |
| candidate-probe-en | 0 | 17.66 |
| candidate-probe-semantic | 0 | 44.03 |
| candidate-probe-tr | 0 | 12.70 |
| candidate-source | 0 | 9.73 |
| candidate-torch | 0 | 111.95 |
| clean-git-init | 0 | 0.08 |
| core-final-check | 0 | 1.48 |
| core-final-install | 0 | 49.42 |
| core-install | 0 | 131.05 |
| core-original | 1 | 3.83 |
| core-overview | 0 | 17.64 |
| coverage-combine | 0 | 0.73 |
| coverage-json | 0 | 1.58 |
| coverage-run | 0 | 211.89 |
| cpu-install | 0 | 179.27 |
| cpu-model-check | 0 | 1.55 |
| cpu-model-install | 0 | 87.81 |
| cpu-probe-en | 0 | 13.23 |
| cpu-probe-semantic | 0 | 30.48 |
| cpu-probe-tr | 0 | 12.95 |
| cpu-source | 0 | 7.92 |
| cpu-torch | 0 | 128.22 |
| final-collect | 0 | 36.84 |
| final-pip | 0 | 5.73 |
| final-pytest | 0 | 252.62 |
| final-ruff | 0 | 0.41 |
| guard-child-linux | 1 | 3.89 |
| guard-child-win | 1 | 11.38 |
| light-absence | 0 | 0.09 |
| light-check | 0 | 0.92 |
| light-collect | 0 | 25.74 |
| light-final-install | 0 | 11.05 |
| light-install | 0 | 189.58 |
| light-python | 0 | 0.05 |
| light-ruff | 0 | 0.75 |
| light-suite-checkout | 0 | 84.23 |
| light-suite | 1 | 114.51 |
| linux-build | 0 | 141.01 |
| linux-collect | 0 | 8.38 |
| linux-cpu-build | 0 | 242.73 |
| linux-cpu-en | 0 | 35.22 |
| linux-cpu-semantic | 0 | 41.58 |
| linux-cpu-tr | 0 | 26.14 |
| linux-final-build | 0 | 8.55 |
| linux-install | 1 | 1.39 |
| linux-inventory | 0 | 1.17 |
| linux-pip | 0 | 0.95 |
| linux-ruff | 0 | 0.76 |
| linux-suite-checkout | 0 | 99.41 |
| linux-suite | 1 | 94.49 |
| linux-version | 0 | 0.80 |
| masked-pooling-candidate | 0 | 85.94 |
| masked-pooling-cpu | 0 | 87.47 |
| post-collect | 0 | 20.17 |
| post-linux | 0 | 180.11 |
| post-pip | 0 | 2.91 |
| post-ruff | 0 | 0.23 |
| post-tests | 0 | 204.58 |
| relocate-modified | 1 | 0.92 |
| relocate-negative | 1 | 0.19 |
| relocate-new | 1 | 1.02 |
| relocate-pass | 0 | 124.73 |
| report-selftest | 0 | 21.70 |
| strict-altered | 1 | 0.41 |
| strict-paths | 0 | 91.08 |
| strict-traversal | 1 | 0.44 |

The initial module-origin probe failed because isolated Python omits the working directory. It passed after explicitly inserting only the preserved checkout for the scripts namespace. An initial package-entry count comparison also flagged duplicate editable metadata. The subsequent check compared all unique names and versions plus actual origins. Neither check required changing any historical files.

## Final repository checks

The working branch remained feature/final-hardening at the opening commit. The final working tree contains 26 modified tracked files and 27 untracked files counted individually across 16-A through 16-F. The index is empty. Whitespace checks passed and tokenization found zero comments on added Python lines. All three new reports have valid relative links. A fresh temporary Git checkout excluded 18 representative private or generated paths and retained five public examples. A tracked-file extension check found no PDF, DOCX, SQLite, model weights or private array files. A pattern scan of changed files found no machine-specific user path or recognized credential pattern after replacing an existing local interpreter path in the parsing document. This scan covers known patterns. The historical frozen source is preserved. No remote job, release or deployment was initiated.

16-F changed the quality workflow, .gitignore, pyproject.toml, docs/SETUP.md and docs/CV_PARSING.md. It added constraints/lexical.txt, constraints/windows-cpu-py311.txt, scripts/offline/sitecustomize.py, scripts/run_offline_tests.py, scripts/check_model_compatibility.py, scripts/verify_restored_result.py and the three FINAL dependency, reproducibility and release reports. The remaining working-tree changes predate this phase.
