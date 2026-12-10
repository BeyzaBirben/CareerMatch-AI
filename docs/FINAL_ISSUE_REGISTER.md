# Final issue register

Revision `3e48f2c` on `feature/final-hardening`. The decision applies to the combined application and research handoff. The offline legacy demonstration can proceed. Signing off the advertised named research profiles requires closing H01. No confirmed P0 or candidate disclosure was found.

| ID | Severity | Evidence | Subsystem and effect | Phase | Blocks delivery |
|---|---|---|---|---|---|
| H01 | P1 | Confirmed | Named 1.1.0 service can silently run with the legacy weights | C | Yes, named-profile reproducibility |
| H02 | P2 | Confirmed | Advertised upload limit override does not reach the parser or UI | B | No, fixed default limits operate |
| H03 | P2 | Confirmed | Cold TF-IDF fallback requires a readable labelled evaluation suite | C | No, checkout includes the suite |
| H04 | P2 | Suspected | Native PDF extraction can consume resources before post-extraction checks | B | No confirmed failure, assess before multi-user exposure |
| H05 | P3 | Confirmed | Image-only PDF loses the actionable OCR warning at the service boundary | D | No |
| H06 | P2 | Confirmed | Private verification root is tied to one Windows user profile | F | No for ordinary installation |
| H07 | INFO | Confirmed | Repeated pool/index work and one ranking worker limit concurrency by design | E | No measured latency breach |
| H08 | INFO | Unverified | Installed dependency advisory status is unknown | B | No known advisory asserted |
| H09 | P3 | Confirmed | Local tool outputs are ignored only by this clone's personal exclusions | F | No currently tracked exposure |
| H10 | P2 | Confirmed | Ordinary CI lacks a suite-wide external-network guard | F | No observed live access |

Counts by severity: P0 **0**, P1 **1**, P2 **5**, P3 **2**, INFO **2**. Evidence: **8 confirmed**, **1 suspected**, **1 unverified**. A confirmed missing control does not establish a security incident.

### H01 · Named research profile

`src/careermatch/services/resources.py:29–34`, `ModelResources.__init__`. Only 1.2.0 supplies the experimental weights when `weights=None`. Every other omitted weight takes `Weights()`. The ranker class and emitted profile name still follow the requested research version. With a demo-mode repository and no database initialization, construct `ModelResources(repo, profile=name)` and inspect `.weights.model_dump()`. In retrieval/skills/experience/role order the observed vectors were legacy **.50/.35/.10/.05**, 1.1.0 **.50/.35/.10/.05**, and 1.2.0 **.40/.40/.15/.05**. Both manifests specify the last vector for the selected research configuration. `tests/integration/test_experimental_profile.py:test_experimental_service_preserves_contract_and_job_cache` supplies weights explicitly only for 1.1.0. This makes an apparently reproducible service request ambiguous for a researcher. Frozen evaluation passes its configuration separately and the stored predictions were verified.

Resolve defaults by named profile in a new production revision. Preserve legacy and explicit research callers, and distinguish any deliberate weight override from the frozen configuration in its provenance. Test each omitted-weight constructor and actual result metadata/components, plus the explicit-weight path. Both manifest inventories contain the resource module. Preserve the historical environments before C.

### H02 · Configured upload limit

`.env.example:2`, `src/careermatch/config.py:13`, `src/careermatch/ui/app.py:129` (`resume_page`), `src/careermatch/services/candidate.py:25`, `parsing/service.py:parse_resume`. With a process-local override of 1 MiB, `Settings().upload_limit_mb` returned 1. `ParsingLimits().max_upload_bytes` still returned 5,242,880. The service constructs the default parser, the UI displays that default and Streamlit separately sets 5 MB. An operator who reduces the advertised setting cannot rely on that reduction. Default file and document limits still apply. Define a single effective application limit bounded by the server and safe parser maximum, or explicitly retire the unused knob. Test a stricter setting through normal UI/service entry points including exactly-at and just-over the limit. The Python consumers are freeze-bound. Resolve the preservation dependency before B changes.

### H03 · Evaluation fixture in production initialization

`src/careermatch/services/resources.py:65–71`, `ModelResources.ranker`, and `src/careermatch/matching/evaluation.py:load_evaluation_fixtures`. On artifact miss the service requests the whole evaluation fixture tuple. The loader opens both training and test JSON, validates relevance keys and split separation, then returns the training corpus. Only that corpus enters `fit`. Thus a missing test file can prevent cold initialization even when the approved training data is intact. This is a packaging dependency. No relevance value enters the scoring function. The loaded-artifact branch verifies the approved ID, while the fallback exposes its computed ID without the same explicit comparison. Retain integrity and split checks in evaluation, provide a standalone approved-corpus load for the production fallback, and define the expected behavior on fingerprint mismatch. Test no artifact, read-only training input, unavailable evaluation suite, wrong artifact and a changed runtime fingerprint. Both Python modules are freeze-bound. Do not retrain or replace historical artifacts to pass the test.

### H04 · Native parser resource boundary

`src/careermatch/parsing/pdf_parser.py:94–96`, `extract_pdf`. The native block extraction returns before the application can inspect the block count and accumulated text. Size, page and object limits run earlier. A process-wide lock also covers extraction. A small accepted upload may still take longer or allocate more memory than the postconditions suggest. No exhaustion or remote exploit was demonstrated. Assess ordinary, generated near-limit PDFs in an isolated process with externally measured RSS/time and concurrent healthy requests. If measurements show an unacceptable bound, isolate parsing or impose a worker budget before native extraction. Add a regression for predictable cancellation and continued service. Freeze-bound. Avoid changing limits or parser semantics without evidence.

### H05 · Recovery guidance for scanned resumes

`src/careermatch/parsing/pdf_parser.py:extract_pdf`, `src/careermatch/services/candidate.py:CandidateService.analyze_resume`, `src/careermatch/ui/app.py:resume_page`. The parser attaches `OCR_REQUIRED` to the no-text exception for image-only documents. A service probe using that exact exception returned `insufficient_resume_text` and only `NO_EXTRACTABLE_TEXT`. The UI can display only the warnings it receives. Preserve the allowlisted hint and offer localized guidance to upload a text-bearing document. Test an image-only document through CandidateService and both UI languages, distinguishing blank or corrupt input. This requires no OCR feature. Service and UI sources are freeze-bound.

### H06 · Private restore portability

`scripts/exploratory/inputs.py:16–18`, `PRIVATE`, `PACKAGE`, `OUTPUT`. The authoritative verifier reads under a literal personal Windows directory. Valid resources restored elsewhere require reproducing that path or changing the runner. Owner-only data is intentional. The present machine verified successfully. Keep the historical runner intact, provide a documented isolated relocation or a versioned verifier accepting a trusted owner root, preserving digest, file allowlist and symlink checks. Test a synthetic package under a second root and rejection of an altered file. The script is outside the two source-file lists. Retain the exact historical runner, inputs and result for reproduction. No personal directory is reproduced here.

### H07 · Throughput and cache boundaries

`services/recommendation.py:RecommendationService._rank` (under `src/careermatch/`), `services/pool.py:read_pool`, `ui/resources.py:current_snapshot`. One worker serializes ranking. Each request builds an index and rechecks the pool. Display validation can scan the pool again. This spends CPU and database time even on job-vector hits, while protecting isolation and freshness. No end-to-end service target was specified. Measure queue wait, warm index work and churn before optimizing. Verify cached and uncached outputs and final pool checks under concurrent readers. All three sources are freeze-bound. Benchmark-only work belongs outside historical sources.

### H08 · Dependency advisory evidence

`pyproject.toml` dependencies and `.github/workflows/ci.yml` quality job. The local resolver check passed. A vulnerability database, signed package provenance and deployed installation were not assessed. No vulnerability is asserted. In B review the exact environment against an approved, dated advisory snapshot, retaining package/version, applicability and decision. Record limitations when unavailable. In F regression-test a separately authorized upgrade in a clean environment and recheck historical lock requirements. Eight runtime versions and the Python patch are bound in the revised state. Do not upgrade the reproduction environment.

### H09 · Portable Git exclusions

`.gitignore`, end of file, and the clone-local `.git/info/exclude`. `git check-ignore -v .codex/x graphify-out/graph.json` attributed both to local exclusions. Neither is tracked at this revision. On a fresh clone operator tools can generate untracked config/graph content during routine work. Provide a portable, scoped ignore policy for these generated paths or document mandatory local setup, and verify with a clean checkout. Keep user-authored instructions distinct from generated outputs. No manifest impact. No local exclusion was edited.

### H10 · Ordinary CI and network isolation

`.github/workflows/ci.yml`, quality job, and `tests/conftest.py:offline_network`, `offline_provider_http`. The workflow enables Hugging Face offline flags, then runs plain pytest. Socket/transport bans are opt-in fixtures and the flags do not block arbitrary provider HTTP or child processes. The prior isolated 15-E run passed offline. A future test could introduce an unintended request without default CI detecting it. In F install dependencies first, then exercise the entire suite with external egress blocked, including subprocesses, allowing any required loopback. Use synthetic transports and a harmless guard self-check. No frozen change required. This is a regression-prevention finding. Applying the existing fixture globally on Windows also blocked the asyncio event loop’s local socket pair. The reverse-order suite passed normally, but the all-socket fixture run had 122 failures. A single Jobicy mock-transport test reproduced the failure during loop creation, before its provider transport was exercised. The F guard must explicitly accommodate loopback IPC. See the test matrix for exact commands and scope.

### Correction dependencies

Preserve and verify the historical environment before any bound-file edit (B). Close H01 before releasing the named research service behavior (C). H05 depends on correct service-to-UI warning propagation (D). Use the same deterministic pools and freshness contract when comparing performance (E). F verifies clean delivery and restoration. G reconciles these results, signs off open risks and preserves previous negative evaluation results.
