# Security verification results

Windows, 30 November 2026, CPython 3.11.9 (64 bit), pytest 9.2.0, PyMuPDF 1.28.2. The active project interpreter was .venv/Scripts/python.exe. The separate historical interpreter and its base executable are recorded in the owner-only recovery record. Initial status on feature/final-hardening showed only the four 16-A reports untracked; HEAD and main were at `3e48f2c747c0c062d17e5403a465f6d13bf223ae`.

### Executed commands

Run in the checkout root. The production checks used PYTHONDONTWRITEBYTECODE=1, PYTHONUTF8=1, HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1 and HF_HUB_DISABLE_TELEMETRY=1. The targeted command includes all seven required modules.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pytest -q tests/unit/test_config.py tests/unit/test_resume_validation.py tests/unit/test_pdf_parser.py tests/unit/test_docx_parser.py tests/integration/test_resume_parsing.py tests/integration/test_recommendation_pipeline.py tests/integration/test_streamlit_app.py
& $py -m pytest --collect-only -q
& $py -m pytest -q
& $py -m ruff check .
& $py -m pip check
git diff --check
git branch --show-current
git status --short
```

| Check | Result on the final source | Exit |
|---|---|---:|
| Seven targeted modules | 128 passed in 17.58 s | 0 |
| Full collection | 1,312 collected in 3.72 s | 0 |
| Full suite | 1,312 passed in 57.41 s (previous baseline 1,300) | 0 |
| Ruff | All checks passed, 0.11 s elapsed | 0 |
| pip check | No broken requirements, 1.48 s elapsed | 0 |
| Isolated targeted privacy regression | Passed; included in both final pytest runs | 0 |
| Guarded provider, storage, service, presentation and session suite | 253 passed in 19.57 s; zero denied external socket events in the pytest process | 0 |
| Git whitespace, branch and status checks | feature/final-hardening; no staged changes | 0 each |

The red test run before the implementation used `python -B -m pytest -q tests/unit/test_config.py tests/integration/test_resume_parsing.py -k "effective_upload or operator_limit or invalid_upload"`. It produced 7 failures and 4 passes (exit 1), including both formats reaching the extraction stub above the stricter limit. Intermediate Ruff findings about imports and closure names were corrected and the complete checks were repeated.

### Regression coverage

- Configuration tests check default 5 MiB, effective settings 1/5/8/20, invalid nonintegral input and a value beyond 20. A UI test rejects an invalid setting without rendering the supplied marker.
- A valid synthetic PDF and DOCX of exactly **1,048,576 bytes** were accepted by the parser and CandidateService with a 1 MiB override. At **1,048,577 bytes** the direct parser rejected a stream even with a larger explicit limit; a failing extraction stub verified early rejection. The service returned FILE_TOO_LARGE and no profile. The library-only test also covers defaults, the explicit caller budget without an operator override and reapplication of the configured ceiling.
- English and Turkish AppTest flows displayed 1 MiB and rejected an oversized replacement. The rejected session held no upload, analysis, result, preferences or edits. The independent session retained its own synthetic profile. Existing tests also cover clearing one session, replacing a previously ranked resume, invalidating prior recommendations and sanitized UI exceptions.
- The extended concurrent recommendation test captured the complete mock request method, URL, headers and empty body; checked two independent candidate markers, raw file BLOB encodings, filenames, contact details, candidate identity, filters and returned serializations; inspected the temporary database dump, embedding keys and shared service; and verified candidate profiles became collectible. Public job-derived explanations and matched skills remain intentionally visible in their own session.
- The guarded run used the existing tests in tests/unit/providers, tests/unit/storage, tests/unit/ui and the integration recommendation, Streamlit, public-provider and job-storage modules. The owner-local `guarded_tests.py` installed a Python audit hook, self-checked it with a synthetic DNS event, reset the counter, allowed loopback and denied external DNS/connect/send operations. Re-run with `& $py -B "$diagnostics/guarded_tests.py"`. This covers the pytest interpreter; native libraries and new interpreters can bypass a Python audit hook. No OS-wide isolation claim is made.

### H04 · Supervised ordinary-document measurements

Predeclared budget per worker: **30 s wall time and 768 MiB process commit**. At budget selection Windows reported 16,437,140 KiB visible RAM and 2,029,364 KiB available. Cases ran serially in disposable workers. The supervisor started the base Python executable directly with the project's source and package paths, assigned it to a Windows Job Object before releasing its input gate, and checked job membership inside the worker. Windows enforced the process-memory limit and kill-on-job-close; the supervisor also enforced the time deadline. Measurement used OS process accounting, including native memory. The owner-local diagnostics directory contains the controller and recorded metrics.

Re-run from the active repository root with `$env:OPENBLAS_NUM_THREADS='1'` and `& $py -B "$diagnostics/measure_pdf.py"`. Wall time includes startup, generation, analysis and exit. Work time begins after document generation. Concurrent work includes service construction and both analyses. One observation per case, without throughput or percentile claims.

| Case | Bytes | Pages | Returned chars | Status | Work s | Wall s | Peak commit MiB | Peak working set MiB |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Small | 882 | 1 | 57 | ready | 0.0043 | 0.547 | 61.70 | 67.84 |
| Multiple pages | 2,140 | 4 | 234 | ready | 0.0046 | 0.547 | 61.87 | 68.01 |
| Two columns | 1,462 | 1 | 134 | ready | 0.0047 | 0.523 | 61.86 | 68.04 |
| Image only | 3,377 | 1 | — | NO_EXTRACTABLE_TEXT | 0.0024 | 0.690 | 61.96 | 67.38 |
| Page limit | 13,080 | 30 | 1,848 | ready | 0.0072 | 0.573 | 61.45 | 67.51 |
| Near text limit | 14,590 | 30 | 194,428 | ready | 0.1178 | 0.720 | 67.36 | 73.41 |
| Over page limit, then same-worker recovery | 13,410 | 31 | — | PAGE_LIMIT_EXCEEDED | 0.0066 | 0.581 | 61.98 | 68.09 |
| Two barrier-synchronized requests | 887 / 884 | 1 each | 62 / 59 | ready / ready | 1.8123 | 2.487 | 172.37 | 197.32 |
| Healthy follow-up | 884 | 1 | 59 | ready | 0.0044 | 0.601 | 62.14 | 68.26 |

Each worker and the controller exited 0. Rejections returned typed application codes. The 31-page case then parsed a healthy document in the same process, and the separate healthy worker also succeeded. The workers exited and job handles closed. Peak working set includes resident shared pages and can exceed private commit. The limits bound the diagnostic workers only. Production still checks some conditions after native text extraction. No production parser architecture change was justified by these ordinary samples.

### Frozen integrity, dependencies and remaining boundaries

All three original verification commands returned 0 before source edits. Both manifests, the existing result and the relocated byte-identical private copy verified in the historical environment before and after the production change. Raw hashes, runtime origin evidence and exact commands are in [historical reproduction](HISTORICAL_REPRODUCIBILITY.md). The post-change comparison also covered the 310 detached source files, both private directory inventories, model resources, Jobicy/board configs and ranking configuration. The live SQLite database and sidecars were excluded; their recorded last-write timestamps predate this task. No private prediction, model download or live provider query was generated.

The dated OSV review found 15 distinct advisories involving three distributions among 80 queried public package/version pairs. The only external advisory data sent were public package names and versions. See the [security audit](FINAL_SECURITY_PRIVACY_AUDIT.md) for individual ranges and reachability. Original dependencies remain in place. Follow-up work includes separate production toolchain/model library review, cross-platform egress isolation, independent physical backup and deployment-specific capacity/security testing. None is needed to reproduce the software test results above.
