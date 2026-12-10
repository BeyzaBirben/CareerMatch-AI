# Final security and privacy audit

30 November 2026. The changes target the local bilingual application. H02 is corrected. H04 has bounded Windows measurements and a residual native-parser risk. H08 now has dated version-level evidence. The historical revision was preserved and verified before production edits. [Recovery procedure](HISTORICAL_REPRODUCIBILITY.md) · [Commands and measurements](FINAL_SECURITY_TEST_RESULTS.md)

### Findings and dispositions

| ID | Severity / evidence | Disposition |
|---|---|---|
| H02 | P2, confirmed | Closed. A configured 1 MiB limit now rejects the first excess byte in the shared upload reader and in the UI workflow. |
| H04 | P2, suspected risk | Characterized. Ordinary inputs did not justify a production parser worker. Public or sustained multi-user workloads remain outside the measured envelope. |
| H08 | INFO, review completed | The installed versions matched 15 distinct advisories after alias deduplication. Two separately actionable dependency groups are listed below. |
| B11 | P2, confirmed version ranges | pip/setuptools build or install exposure. Review and update the clean production provisioning environment in F before handling untrusted packages. |
| B12 | P2, confirmed version ranges, application reachability conditional | Transformers advisories involve model configurations, training, conversion, generation or export. The pinned local encoder limits exposure. Validate a separately versioned upgrade before expanding the trust boundary. |
| H01/H03, H05, H06/H09/H10 | Earlier dispositions | Remain assigned to C, D and F respectively. The local historical recovery launcher does not replace the portable verifier work in F. |

### H02 · Effective upload policy

Previously Settings accepted an operator value while the UI and parser independently used 5 MiB. A failing regression reached real document extraction on an oversized PDF and DOCX. The corrected Settings defines a default of 5 and a supported configuration range of 1–20 MiB. Values 6–20 remain readable for compatibility but the effective application limit is capped at 5. Zero, negative, nonintegral and over-maximum values fail validation. An invalid configuration produces a generic application message. Safe parser errors contain a code, without the original setting value.

The UI displays the effective value in both languages. Its callback checks the upload object's byte size before copying its contents. On rejection it replaces the workflow, invalidates the previous candidate and rotates the uploader. The server can receive a file up to its separately configured Streamlit transport ceiling (5 MiB in the repository) before the application rejects it. Application-level rejection does not prevent transport buffering. The parser enforces the operator ceiling on byte buffers and bounded stream reads before opening a PDF or ZIP. CandidateService calls the same parser. Existing explicitly configured library-only ParsingLimits remain available when no deployment override is supplied, with the existing absolute 20 MiB validator. Supplying a larger parser limit cannot override a configured stricter deployment limit. Page, object, ZIP, XML, filename, MIME and signature checks remain in their original paths.

The bound changes are in config.py, parsing/limits.py, parsing/validation.py, ui/app.py, ui/i18n.py and ui/session.py under src/careermatch. The UI and service no longer disagree about the application ceiling. The historical revised manifest belongs to its preserved source checkout.

### H04 · Parser resource boundary

The parser opens the document from memory, checks encryption, page and object counts, then requests native text blocks, excluding images. Block-count and cumulative character checks run after native extraction. The lock covers native diagnostic settings and parsing; the context manager restores settings and clears warnings. The document is closed on return and rejection. Synthetic Windows measurements include near-limit text, a 31-page rejection and simultaneous requests; see the results table. None approached the diagnostic commit cap or deadline. The healthy control succeeded in the rejected request's process and in a separate final worker. No PDF extraction algorithm, limiter or OCR capability was added. Native allocation before Python regains control, parser bugs, hostile workloads and serialized contention remain risks for a public service.

### Candidate and application boundaries

| Boundary | Evidence |
|---|---|
| Upload, name and parsed text | Session Workflow owns the upload. Oversized replacement discards both upload and previous workflow; a second independent session retains its own sentinel. Invalid and corrupt files produce sanitized errors. Raw documents are neither logged nor deliberately stored. |
| Evidence, edits and preferences | CandidateProfile, skill offsets, accepted/excluded decisions and the generated plan are used locally. Public analysis excludes the private profile and extraction; public recommendation serialization excludes the plan. Canonical matched skills/explanations are candidate-derived and appropriate for that user's results. |
| Models and shared services | Model resources, indexes and job-vector cache are shared. Candidate vectors are computed on the request path. Concurrent requests return different recommendations. A weak-reference regression checks that the two candidate profile objects are collectible after caller references are released, while the service is still alive. This checks application reachability for those objects. |
| Temporary SQLite and mock HTTP | The integration test examines a complete SQL dump, job-only embedding keys, serialized responses, captured logs and complete mock GET messages. Two independent markers, contact details, file names, raw document BLOB encodings and sensitive plan inputs are checked at the relevant boundaries. The generic feed and status requests have no body. Local requests report zero sync attempts. |
| Untrusted job data and display | Escaped job titles, plain-text employer display, provider attribution, safe errors and validated original Jobicy links have dedicated UI regressions. External image syntax and credential-bearing or misleading URLs are rejected. Descriptions feed local normalization and evidence extraction. The application does not execute provider markup. |
| Provider and database policy | Fixed HTTPS endpoints, certificate checks, disabled redirects/proxies, board authorization, bounded streaming, validation of cursors/status IDs, retries and deadlines constrain requests. Jobicy runs only after explicit operational authorization. Four unresolved boards remain disabled. SQLite uses parameterized values, validated paths/mode, explicit migrations, immediate write transactions and FK rules. Cached job vectors are checked for size, checksum, finite components and normalization. Test databases were temporary. |
| Residual limits | No physical memory erasure, browser cache erasure, forensic deletion, deployment ACL certification or full-subprocess/network enforcement claim. AppTest is not a browser accessibility or public-load certification. |

### H08 · Installed distribution advisories

On 30 November 2026 the OSV PyPI version API was queried for 80 distinct external package/version pairs from the existing interpreter. Only public package identifiers and versions were sent. The PyTorch local build suffix was stripped for the upstream version lookup. No scanner or dependency was installed. Results were checked for pagination, withdrawn entries and alias duplication. Source ranges below are OSV ecosystem records; a last-affected tag does not prove a particular later release is safe. [OSV API](https://google.github.io/osv.dev/api/)

No match was returned for the queried versions of PyMuPDF 1.28.2, python-docx 1.2.0, lxml 6.1.3, Streamlit 1.67.0, HTTPX 0.28.1, httpcore 1.0.9, h11 0.16.0, anyio 4.16.0, certifi 2026.10.23, Pydantic 2.14.3, pydantic-core 2.50.4, NumPy 2.4.6, SciPy 1.17.1, scikit-learn 1.9.1, torch 2.15.0+cpu, sentence-transformers 5.7.0 or safetensors 0.8.0. This review does not inventory OS DLLs, Python interpreter CVEs or independently bundled native components. A successful pip check establishes dependency consistency.

| Installed | Affected range | Applicability, consequence and mitigation | Advisory |
|---|---|---|---|
| pip 24.0 | <25.3 | Fallback source-archive extraction can write beyond the intended tree. Prefer verified wheels in isolated builds. | [CVE-2025-8869](https://osv.dev/vulnerability/GHSA-4xh5-x5gv-qwph) |
| pip 24.0 | <26.1 | Archive-type ambiguity affects package installation. Restrict package sources and verify hashes. | [CVE-2026-3219](https://osv.dev/vulnerability/GHSA-58qw-9mgm-455v) |
| pip 24.0 | <26.0 | Untrusted wheel extraction can write outside the target directory. Constrain installers to a disposable environment. | [CVE-2026-1703](https://osv.dev/vulnerability/GHSA-6vgw-5pg2-w6jp) |
| pip 24.0 | <26.1 | Post-install self-check may import newly installed code. Use vetted wheels and a patched installer. | [CVE-2026-6357](https://osv.dev/vulnerability/GHSA-jp4c-xjxw-mgf9) |
| pip 24.0 | <26.2.0 | Index URL decoding can select unintended content. Restrict indexes and verify archive identity. | [CVE-2026-13346](https://osv.dev/vulnerability/GHSA-qwm4-qh6w-59xr) |
| pip 24.0 | <26.1.2 | Entry-point installation can write outside its target. Review wheel provenance and isolate installation. | [CVE-2026-8643](https://osv.dev/vulnerability/GHSA-wf93-45jw-7689) |
| setuptools 78.1.0 | <78.1.1 | Legacy package download path allows unintended writes. Avoid legacy downloads. | [CVE-2025-47273](https://osv.dev/vulnerability/GHSA-5rjg-fvgr-3xxf) |
| setuptools 78.1.0 | <83.0.0 | macOS source distribution creation may include excluded files. Scope applies when building there; inspect source archives. | [CVE-2026-59890](https://osv.dev/vulnerability/GHSA-h35f-9h28-mq5c) |
| setuptools 78.1.0 | >=38.2.2, <84.1.0 | Legacy Windows wheel metadata can redirect writes. Avoid that installation route and use vetted artifacts. | [GHSA-xmj3-9gf7-h52w](https://osv.dev/vulnerability/GHSA-xmj3-9gf7-h52w) |
| Transformers 4.57.6 | <5.3.0 | Untrusted causal-model configuration can trigger code loading. CareerMatch uses a fixed local encoder, verified assets and offline loading. | [CVE-2026-4372](https://osv.dev/vulnerability/GHSA-29pf-2h5f-8g72) |
| Transformers 4.57.6 | <5.0.0rc3 | Trainer code execution. No Trainer or model training in the application. | [CVE-2026-1839](https://osv.dev/vulnerability/GHSA-69w3-r845-3855) |
| Transformers 4.57.6 | <5.5.0 | LightGlue model initialization can execute code. Only the reviewed E5 architecture is accepted. | [CVE-2026-5241](https://osv.dev/vulnerability/GHSA-fgcw-684q-jj6r) |
| Transformers 4.57.6 | 4.49.0 through 5.8.1 inclusive | Custom generation code may be fetched before trust consent. No generation workflow; enforce local-only assets. | [CVE-2026-80047](https://osv.dev/vulnerability/GHSA-x9r9-c232-4q39) |
| Transformers 4.57.6 | <5.10.0 | Model export with untrusted template names may write outside the output. No user-controlled model export. | [CVE-2026-9856](https://osv.dev/vulnerability/GHSA-xrqw-3rrv-vx5w) |
| Transformers 4.57.6 | through 5.0.0-rc0 inclusive | X-CLIP conversion deserializes untrusted checkpoints. No checkpoint conversion or user-supplied models. | [CVE-2025-14929](https://osv.dev/vulnerability/PYSEC-2025-217) |

**Upgrade disposition.** Installation/build issues apply during provisioning, including when the installed tools are reused outside this app. A patched, isolated production toolchain is required before processing untrusted package artifacts. For these matches, pip 26.2.0 and setuptools 84.1.0 are the highest listed fixed thresholds; recheck all advisories on the actual upgrade date. The installed Transformers range matches six issues. No reachable vulnerable operation was established in the restricted E5 inference path. A production migration needs a compatibility review of the current <5 declaration, matching tokenizer/embeddings, offline loading, cache identity, output order, and fresh installation on both operating systems. Preserve the bound 4.57.6 historical environment. No package update or exploit reproduction occurred.

### Delivery assessment

16-C can proceed in the versioned production checkout while the preserved verifier continues to guard historical evidence. The local demonstration passed the tested privacy and resource boundaries. Public multi-user exposure requires independent native-worker controls or equivalent deployment isolation, capacity evidence, appropriate operational access controls and the separate dependency/CI review. The production default remains legacy.
