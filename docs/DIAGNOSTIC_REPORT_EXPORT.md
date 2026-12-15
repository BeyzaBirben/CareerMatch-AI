# Diagnostic report export · schema 1.0

A reviewer can inspect one candidate test from analysis to job evidence without collecting screenshots. Use fictional candidates and an access-controlled local instance. The report describes a single request. It cannot reproduce a ranking from scratch.

## Download a test

1. Start the [local application](SETUP.md). Choose **Explore offline demo** for synthetic postings with local E5, or use the test encoder for a lightweight check.
2. Analyze a PDF or DOCX, review skills, select target roles and confirm preferences. Unknown experience can be left blank. A known zero is a separate value.
3. On **Job matches** / **İş eşleşmeleri**, select **Generate matches** / **Eşleşmeleri oluştur**. Review the results and expand **Test & Diagnostics Report** / **Test ve Tanılama Raporu** below the diagnostics.
4. Enter a test code such as `01_Backend_EN` or `02_Backend_TR` and press Enter. Avoid names, contact details and secrets. The filename retains up to 48 ASCII letters, digits, underscores and hyphens with a fallback of `test`.
5. Keep both checkboxes off for the smallest disclosure. The first adds confirmed country and city. The second is available only for synthetic results. Wait for the controls to update.
6. Choose **Download diagnostic report (.zip)** / **Tanılama raporunu indir (.zip)**. Open `CareerMatch_01_Backend_EN.zip` and start with `summary.md`. For independent tests use distinct IDs.

The UI and service explanations support English and Turkish. The technical summary and field names use English. Changing the interface language does not translate a previous request. The confirmed explanation language is recorded separately.

## Contents and interpretation

The ZIP holds UTF-8 files with fixed, flat names. Both total payload size and archive size are capped at 8 MiB. Oversized exports fail without delivering a truncated report. JSON numbers use the original service precision. Missing scores remain `null`, CSV cells can be empty and the summary uses `None` for unspecified or unavailable values.

| Entry | What to check |
| --- | --- |
| `manifest.json` | Schema and application versions, test ID, UTC generation and ranking timestamps, source, explanation language, profile, freshness, inclusions, omissions and SHA-256 of each other entry. Verify against the uncompressed bytes. These hashes detect changes but do not authenticate the sender. |
| `summary.md` | Candidate stages, counts of distinct skills per status, roles, filters, pool and ranking, gap frequencies, model identities, runtime, warnings and limits. |
| `candidate_analysis.json` | Parsing status and format, skill extraction status, taxonomy, positive, learning, negated and ambiguous mentions, confirmed edits, suggestions, selected roles and safe codes. A failed document's suffix indicates the submitted format only. |
| `preferences.json` | Confirmed roles, years, remote and employment filters, age limit in days, requested count, source, request mode, refresh authorization and language. Demo refresh is simulated. |
| `recommendations.json` | Ordered array with original provider metadata, validated source link or null, observation times, geographic assessment, retrieval channels and ranks, fusion, components, weights, evidence, requirement groups, skill observations, explanations, codes and model identities. |
| `recommendations.csv` | One row per returned job. Dotted headers follow JSON fields. Lists use a vertical bar. Formula-like text receives a leading apostrophe. Numeric scores retain their signs. Use JSON for exact text. |
| `skill_gaps.json` | Same calculation as the gap page. Each numerator counts jobs with that finding. The denominator is the number of assessable returned jobs. Alternatives stay grouped. An empty tally with zero assessable jobs supplies no evidence of coverage. |
| `diagnostics.json` | Request status, analysis and ranking stage seconds, initialization counts, job-vector hits and misses, sync outcome and transport attempts, pool exclusions and budget omissions. Hit rate is hits divided by hits plus misses, or null without lookups. Timings overlap and should not be summed. |
| `system_status.json` | Read-time aggregate availability, storage, permission and synchronization state, local weight presence, loaded resources, application and runtime versions. Shared resource state may change between downloads. Request counters belong to the original request. |
| `job_descriptions.json` | Optional synthetic descriptions for the returned demo identities only. |

Use the manifest schema version when reading the payloads. A test encoder uses demo storage and is identified by `source=test`. The active production profile remains `legacy`. Compare `quality.configured_weights`, `quality.available_weight` and `quality.effective_weights` before interpreting a score. A retrieval-only result does not establish that the candidate meets the requirements. As of 17-E, `recognized_role` contains the canonical display name when role evidence is available, and remains null for unknown or ambiguous roles. `role_code` continues to report the existing role comparison. The report also includes structured role and seniority evidence, selected levels, compatibility decisions and pool counters. Schema 1.0 readers can continue using the existing keys. [Role and seniority evidence policy](REAL_WORLD_ROLE_SENIORITY_VALIDATION.md) Unknown free-text requirement labels are counted without copying the text. No new interpretation, candidate embedding or score is produced.

## Privacy and permissions

The report builder selects fields explicitly. It omits the uploaded file, filename, CV text and spans, contact fields, unrestricted messages, storage paths, vector arrays, query strings, credentials and private evaluation data. The location of a posting and the geographic decision can still appear when candidate country and city are withheld. Skills, inferred roles and preferences can identify a person. The ZIP is unencrypted. Review it before sharing, use a private channel and remove local copies when finished.

Jobicy display permission grants no description redistribution rights. Live descriptions and requirement excerpts stay excluded even if requested programmatically. Lever and Greenhouse remain disabled. The optional text path checks isolated demo storage, synthetic source state and the built-in synthetic listing URL pattern. No external site is consulted. The manifest records why optional fields or files were omitted.

## Failure and freshness

* An unreadable document provides a partial report on **Resume analysis** / **CV analizi**. A scanned PDF can report `NO_EXTRACTABLE_TEXT` and `OCR_REQUIRED`. An unexpected failure supplies a generic status. Stages that never ran and unavailable measurements are distinguished. Analysis-only requests do not open a job database for reporting.
* Empty or failed searches retain a report on **Job matches**. The JSON array is empty and the CSV has only its header. The prior request is discarded before a retry. A missing ranking timestamp is expected.
* The normal results check runs on display and periodically while visible. Each download checks the selected pool and deadlines before construction and again before returning bytes. The repository filters revoked, closed and expired records. If a snapshot is invalid, the download is blocked. Generate a new request after reviewing the source and freshness.
* Replacement, clearing, source changes, edits and new requests invalidate prior download callbacks. The native Streamlit button builds a new ZIP in memory on demand. The application keeps no archive cache or report files. Streamlit briefly serves the completed download via its media handling. Previously delivered copies cannot be revoked. Keep the server on loopback for controlled testing.
* The button requires Streamlit deferred downloads, tested with 1.67.0. Builds without that capability show a compatibility message. Local weight presence alone cannot prove model usability.

## Verification

Run from the repository root in the [configured environment](SETUP.md).

```powershell
python -m scripts.run_offline_tests -q tests/integration/test_diagnostic_export.py tests/unit/ui tests/integration/test_streamlit_app.py tests/integration/test_recommendation_pipeline.py
python -m scripts.run_offline_tests --collect-only -q
python -m scripts.run_offline_tests -q
python -m ruff check .
python -m pip check
```

The regression tests use temporary databases, mocked discovery and a synthetic encoder. They check manifest hashes, Unicode, numeric equality, zero versus unknown, formula protection, grouped gaps, consent, privacy sentinels, isolation, repeated downloads, failure states and invalidation including expiry during serialization.

For a browser check, use the approved local E5 assets with isolated synthetic discovery. Download twice in each of two separate English and Turkish browser sessions. Compare ranks, titles and four-decimal score and weight displays to the ordered JSON rows. Verify every hash, check for candidate markers and confirm unchanged ranking and provider request counts. Check a scanned document and advance the demo clock past the freshness window. Demo observation times follow the simulated clock. Report generation uses wall-clock UTC. These tests establish export consistency on fictional inputs and provide no model-quality or live provider availability estimate.

## Requirement and experience fields

Schema 1.0 includes additive `requirements.interpretation_version`, `requirements.experience` and `requirements.technology_tenure_assessable` fields. Experience items include scope, kind, normalized year bounds, original unit, canonical skill names and source. Existing minimum and comparison keys remain available. Requirement offsets, source excerpts and raw resume text stay outside the archive. Downloading uses the stored recommendation evidence. [Extraction and export policy](REAL_WORLD_REQUIREMENT_EXTRACTION_VALIDATION.md)

## Ordering policy and qualification evidence fields

Schema 1.0 includes additive `ordering_policy` keys in `manifest.json`, `preferences.json` and `diagnostics.json`, plus `seconds.ordering_policy`. Each recommendation row and `recommendations.csv` preserve `relative_score` unchanged while adding `ordering_policy`, `ordering_policy_version`, `ordering_policy_parameters`, `ordering_score`, `legacy_rank`, `ordering_reasons` and `qualification_evidence`. Downloading triggers no additional ranking, interpretation or model inference. [Evidence-aware ranking and export verification](REAL_WORLD_EVIDENCE_AWARE_RANKING_VALIDATION.md)

Additive Task 17-H diagnostics add `diagnostics.json.interpretation_cache` (request-level hits, misses, `hit_rate` set to `null` when zero lookups occurred, `interpreter_calls`, insertions, evictions, invalidations, safe reasons, lookup/compute seconds, `cache_version`, bounds), timing keys `job_interpretation_cache_lookup` and `job_interpretation_compute`, and read-time shared cache state in `system_status.json.interpretation_cache` (`scope: "process_local_shared_read_time"`) alongside separate job vector cache metrics in `cache`. Cache keys and raw descriptions remain excluded. [Interpretation cache validation](REAL_WORLD_JOB_INTERPRETATION_CACHE_VALIDATION.md)
