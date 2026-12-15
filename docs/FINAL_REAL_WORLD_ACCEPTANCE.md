# Task 17-I — Final Comparative Validation and Acceptance Report

## 1. Project scope and two-stage acceptance model

This report records the final comparative engineering validation of CareerMatch-AI on branch `validation/final-comparative-acceptance` (`HEAD = 4c4165ece45079cde28c4bff472bb19e1ed8c43b`), spanning Tasks 01–16 and Tasks 17-A through 17-H without adding new ranking policies, changing nominal weights, or upgrading dependencies.

Acceptance is explicitly partitioned into two stages:

- **Stage A — Controlled engineering validation (COMPLETED / PASSED):** Reproducible offline verification across archived code revisions, fictional PDF/DOCX/scanned candidate fixtures, synthetic role/requirement/ranking datasets with approved local E5 (`intfloat/multilingual-e5-small`), bounded interpretation caching, Chrome headless browser and Streamlit `AppTest` workflows, full offline regression suite (`1,679` tests), and preserved historical scientific verification (`4/4` `RC=0`).
- **Stage B — Owner-operated real-world live Jobicy acceptance (EXECUTED OBSERVATIONALLY; POST-RW09 LIVE FRONTEND CHECK COMPLETED):** Six unrestricted live Jobicy candidate tests, one scanned-PDF failure test, two seniority-filtered live candidate tests (Junior Frontend and Internship/Junior Flutter), and manual URL inspection of `jobicy:162100` were executed locally by the project owner, leading to identification and remediation of RW09. Following the RW09 fix (`bilingual-2`) and a Streamlit restart, the owner repeated the unrestricted live Frontend EN test (`CareerMatch_Final_RW09_Frontend_EN.zip`) and independently verified `jobicy:162100` with `0` provider refresh attempts. Because the remaining five live candidate tests (`Backend EN`, `ML EN`, `Data Analyst TR`, `DevOps TR`, `Flutter Junior TR`) have not been re-executed end-to-end after the RW09 patch, the six-candidate summary totals below reflect pre-RW09-fix observations and must not be claimed as re-verified across all candidates.

## 2. Verified application versions and controlled methodology

Controlled cross-version comparisons extracted immutable Git snapshots via `git archive` into temporary directories alongside identical approved local TF-IDF (`16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`) and local E5 (`revision 614241f622f53c4eeff9890bdc4f31cfecc418b3`, semantic ID `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953`) assets under `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`:

| Stage | Git Revision | Key Milestone |
|---|---|---|
| **17-A** | `939d6d5` | Privacy-aware diagnostic export before Tasks 17-D–17-H |
| **17-F** | `c72d558` | Bilingual skill-context, role/seniority, requirement/experience extraction |
| **17-G** | `ac8f03e` | `QualificationEvidence` taxonomy & opt-in alternative ordering policies |
| **17-H** | `4c4165e` (`HEAD`) | Bounded process-local LRU `JobInterpretationCache` (`job-interp-cache-v1`) |

All automated runs used temporary SQLite demo databases, synthetic fixtures, zero live HTTP requests, and immutable model parameters (`legacy` profile weights `0.50 / 0.35 / 0.10 / 0.05`; Weighted RRF `0.40 / 0.60`, `k = 10`).

## 3. Preserved original baseline (seven local diagnostic archives)

Inspection and SHA-256 manifest verification across all seven original local archives (`CareerMatch_01_Backend_EN.zip` through `CareerMatch_07_Scanned_PDF.zip`, schema `1.0`, app `0.1.0`, `source = live`) confirmed:

- Every ZIP manifest passed byte-for-byte SHA-256 verification (`7/7`).
- Six candidates evaluated against `224` ranked Jobicy listings per request (`60` returned recommendations spanning `49` distinct job identities).
- Candidate extraction before Task 17-D detected `44` of `51` expected positive skills (`8/8` Backend, `9/9` Frontend, `3/9` ML, `7/8` Data Analyst TR, `11/11` DevOps TR, `6/6` Flutter Junior TR).
- All `60` returned recommendations reported `ROLE_UNKNOWN`; `19/60` carried assessable skill requirements; `57/60` carried unclassified technical mentions; `40/60` relied strictly on textual retrieval (`5/6` rank-1 items were retrieval-only); and only `1/60` recognized a positive numerical minimum experience requirement.
- Warm request median across the 5 post-E5-init candidates (`e5_initializations = 0`) was `16.1686 s` total and `12.5178 s` for `job_interpretation` (first cold request `29.2572 s` including `e5_initializations = 1`).
- `CareerMatch_07_Scanned_PDF.zip` recorded `status = "insufficient_resume_text"`, warnings `["NO_EXTRACTABLE_TEXT", "OCR_REQUIRED"]`, and zero cached profile leakage.

Because live job descriptions were omitted from archived ZIPs without redistribution rights, the original 224-job pool cannot be reconstructed and old vs future live pools differ materially.

## 4. Final candidate extraction validation (PDF, DOCX, and scanned PDF)

Running both the original fictional CV package (`CareerMatch_AI_Test_CV_Paketi.zip`: 6 PDF, 6 DOCX, 1 scanned PDF) on `17-A` (`939d6d5`) vs `17-H` (`4c4165e`):

- **17-A (`939d6d5`):** Detected `44/51` positive skills on both PDF and DOCX (missing `Deep Learning`, `Git`, `NumPy`, `Pandas`, `Python`, `Scikit-learn` on `03_ML_EN`; missing `Pandas` on `04_Data_Analyst_TR`), confirming exact reproduction of the historical baseline.
- **17-H (`4c4165e`):** Detected **`51/51` (100%)** expected positive skills identically on **both PDF (`51/51`) and DOCX (`51/51`)** across all six candidates (`8`, `9`, `9`, `8`, `11`, `6`).
- **Context separation:** Learning mentions (`Redis` on 01, `TensorFlow` on 03, `Machine Learning` on 04, `Kotlin` on 06) and negated mentions (`Kubernetes` on 01/03, `Angular` on 02, `Apache Spark` on 04, `Microsoft Azure` on 05, `Swift` on 06) remained strictly excluded from `detected_skills`; `confirmed_skills` stayed empty until explicit user review; all expected canonical roles appeared in `suggested_roles`.
- **Scanned PDF and recovery:** `07_Scanned_Backend_EN.pdf` produced `insufficient_resume_text`, `NO_EXTRACTABLE_TEXT`, `OCR_REQUIRED`, cleared prior candidate state (`Workflow.replace`), prevented stale result reuse, and recovered cleanly upon re-uploading `01_Backend_EN.pdf`. Explicit `0.0` experience (`06_Flutter_Junior_TR`) remained distinct from unknown (`None`).

## 5. Role, seniority, requirement, and experience findings

Controlled progression from `17-A` (`939d6d5`) to `17-H` (`4c4165e`) on the frozen synthetic benchmarks (labels AI-assisted engineering fixtures, not human annotations):

| Metric | 17-A (`939d6d5`) | 17-F (`c72d558`) | 17-G (`ac8f03e`) | 17-H (`4c4165e`) |
|---|---:|---:|---:|---:|
| Synthetic titles correct role decision (`16` titles) | `8 / 16` | `16 / 16` | `16 / 16` | `16 / 16` |
| Synthetic titles wrong role assigned | `0` | `0` | `0` | `0` |
| Title seniority level accuracy | Unsupported | `16 / 16` | `16 / 16` | `16 / 16` |
| Requirement `skills` F1 (`17` EN/TR passages) | `0.5714` | `0.9630` | `0.9630` | `0.9630` |
| Requirement `skills` Precision / Recall | `0.8571 / 0.4286` | `1.0000 / 0.9286` | `1.0000 / 0.9286` | `1.0000 / 0.9286` |
| Structured experience F1 | `0.1053` | `0.8571` | `0.8571` | `0.8571` |
| General numeric minimum correct (`17` passages) | `7 / 17` (`0` zero) | `17 / 17` (`2` zero) | `17 / 17` (`2` zero) | `17 / 17` (`2` zero) |

**Seniority preference validation (`17-H`, real local E5, 10 synthetic jobs):** Scenario A (unrestricted) kept all `10` active jobs eligible (recording `1` unknown and `2` conflicting seniority listings). Scenario B (candidate-specific seniority filters) enforced strict matching (`unknown_included` only when `"unknown"` was explicitly selected, `conflicting` excluded when filter active) and preserved numerical `minimum_years = None` on Senior/Junior postings lacking explicit year counts (never deriving years from seniority titles).

## 6. Ranking quality and ordering-policy comparison (real local E5)

Evaluated on `tests/fixtures/ranking/evidence_policy_comparison.json` (`6` candidates × `14` jobs = `84` pairs) with real local E5 (`d25f6fda7060...`) and approved TF-IDF (`16051c45f9c2...`):

| Version & Policy | NDCG@5 | NDCG@10 | P@5 | P@10 | R@10 | MRR | EN NDCG@5 | TR NDCG@5 | `ROLE_UNKNOWN` | Assessable Skills | Retrieval-Only |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **17-A `legacy`** | `0.942932` | `0.976010` | `0.6000` | `0.5000` | `1.0000` | `1.0000` | `0.953750` | `0.932115` | `12/84` | `36/84` | `12/84` |
| **17-F `legacy`** | `0.981949` | `0.987893` | `0.7000` | `0.5000` | `1.0000` | `1.0000` | `0.979835` | `0.984063` | `6/84` | `66/84` | `6/84` |
| **17-G `legacy`** | `0.981949` | `0.987893` | `0.7000` | `0.5000` | `1.0000` | `1.0000` | `0.979835` | `0.984063` | `6/84` | `66/84` | `6/84` |
| **17-H `legacy`** | **`0.981949`** | **`0.987893`** | `0.7000` | `0.5000` | `1.0000` | `1.0000` | `0.979835` | **`0.984063`** | `6/84` | `66/84` | `6/84` |
| **17-H `coverage_adjusted`** | `0.978020` | `0.984427` | `0.7000` | `0.5000` | `1.0000` | `1.0000` | `0.964589` | `0.991451` | `6/84` | `66/84` | `6/84` |
| **17-H `evidence_aware`** | `0.978056` | `0.984321` | `0.7000` | `0.5000` | `1.0000` | `1.0000` | `0.972048` | `0.984063` | `6/84` | `66/84` | `6/84` |
| **17-H `evidence_grouped`** | `0.980500` | `0.981745` | `0.7333` | `0.5000` | `1.0000` | `1.0000` | `0.985485` | `0.975515` | `6/84` | `66/84` | `6/84` |

Every ordering policy operated on the complete ranked candidate-specific pool before `top_k` truncation (`top_k = 3` matched `matches[:3]` identically across all alternatives), preserved `relative_score`, kept `17-G == 17-H` identically, and separated `unsupported_signals` from `negative_signals`. Because `legacy` delivered the highest overall NDCG@5 (`0.981949`) and NDCG@10 (`0.987893`) without promoting mismatched high-coverage postings over relevant concise postings, **`legacy` remains the recommended production default** for both matching profile and ordering policy, with `QualificationEvidence` transparency active everywhere and alternative policies available opt-in.

## 7. Interpretation cache equivalence and performance (`17-G` vs `17-H`)

Evaluated across identical synthetic 224-job EN/TR pools (`SyntheticBackend`, prewarmed SQLite embeddings) using the six real fictional CVs (`01_Backend_EN.pdf` .. `06_Flutter_Junior_TR.pdf`) in clean separate subprocesses:

- **Exact equivalence:** `eq_mismatches = 0` across all 6 candidates (identical `RecommendationItem` payloads, scores, ranks, evidence, explanations, and `skill_gaps`).
- **Interpreter invocations (`RequirementInterpreter.interpret`):** Reduced from **`1,344`** (`17-G`, `224 × 6`) to **`224`** (`17-H`, **`-83.3%`**).
- **Stage measurements (`17-H`):**
  - Cold process init (prewarmed DB): `1.7067 s` (`17-G`: `1.6406 s`).
  - Cold interpretation cache (Candidate 1 `01_Backend_EN.pdf`): `224` embedding hits / `0` misses, `0` interp hits / `224` misses, `224` calls, `1.0876 s` interpretation (`1.6101 s` total).
  - Warm interpretation cache (Candidates 2–6): **`224/224` interp hits, `0` misses, `0` calls** per candidate; `0.00012 s–0.00097 s` lookup, `0.0040 s–0.0056 s` interpretation stage, **`0.4411 s–0.5225 s`** total request time (`17-G`: `1.4571 s–1.5528 s`).

*(Note: Synthetic pool latencies isolate interpretation and ranking and must not be equated directly with uncached real-world Jobicy descriptions.)*

## 8. English/Turkish browser and local E5 application validation

- **Headless Chrome + Playwright Core (`Chrome 159.0.8154.59`, local E5, offline flags):** [verify_streamlit_demo.py](../scripts/verify_streamlit_demo.py) + [verify_streamlit_ui.cjs](../scripts/verify_streamlit_ui.cjs) exited **`0` in `81.94 s`** across two isolated concurrent browser sessions, EN & TR workflows, all 8 pages, responsive viewports (`1024`, `768`, `390`, `320` with zero text overflow), passive clock expiration (`0 → 25,200 s`), OCR warning recovery, preference invalidation, session reset, and `0` external network attempts.
- **Real Local E5 Streamlit `AppTest` + Diagnostic Export:** Verified 8 pages, EN Cold (`10` misses) → EN Warm (`10` hits, `evidence_aware` opt-in) → TR Warm (`10` hits, `0` calls across language switches), `Clear candidate data` preserving `10` shared `interpretation_cache` entries while clearing candidate state, isolated concurrent sessions, SHA-256 ZIP manifests, `0` extra interpretation calls on ZIP export, partial reports on scanned PDF (`not_executed`) and empty geography (`no_geographically_eligible_jobs`), and blocking of stale snapshot downloads.

## 9. Regression, network guard, and historical integrity

- **Targeted offline regression suite (`8` modules covering RW09 & interpretation cache):** `290 passed in 42.01 s`, `External network attempts denied: 0`, `RC=0`. *(Prior full Task 17-I targeted run: `348 passed in 46.21 s`.)*
- **Full collection & suite:** `1,707 tests collected in 3.95 s` (`RC=0`), **`1,707 passed in 111.79 s`** (`0:01:51`, `0` skipped, `0` failed, `External network attempts denied: 0`, `RC=0`).
- **17-passage extraction re-run (`bilingual-2` after RW09 fix):** Re-running [check_requirement_extraction.py](../scripts/check_requirement_extraction.py) without modifying reference labels preserved identical metrics (`skills` TP/FP/FN = `26/0/2`, Precision = `1.0000`, Recall = `0.9286`, F1 = `0.9630`; structured experience F1 = `0.8571`; general minima correct = `17/17`, `0` false numeric minima, `2/2` explicit zeros).
- **Negative network control:** Python `sys.audit` hook cleanly blocked external `socket.getaddrinfo` and `socket.connect` (`PermissionError`), logging `['socket.getaddrinfo', 'socket.connect']` (`RC=0`), while allowing loopback UI/IPC traffic.
- **Code & Git hygiene:** `ruff check .` (`RC=0`), `pip check` (`RC=0`), `git diff --check` (`RC=0`), empty Git index (`git diff --cached --exit-code` `RC=0`), `0` added Python comment tokens.
- **Historical verification (preserved standalone environment):** All four established commands returned `RC=0` with unchanged SHA-256 digests (`019ddf6c...`, `cb10ef8d...`, exploratory `verify completed`, `verify_restored.py` `verify completed`). Frozen private scoring was never rerun.

## 10. Stage B owner-operated live Jobicy observations and RW08/RW09 resolution

The project owner executed the manual live Jobicy tests described in [Final Manual Acceptance Guide](FINAL_MANUAL_ACCEPTANCE_GUIDE.md) before the RW09 patch (`bilingual-1`). Original baseline diagnostic archives were preserved unmodified and were not regenerated retroactively. Because the initial (`224` jobs) and final (`231` jobs) live Jobicy pools differ in listing identities, publication dates, descriptions, seniority tags, and candidate eligibility, the table below records **observational results rather than controlled causal benchmarks**:

| Live Acceptance Metric | Initial Live Run | Final Live Run (pre-RW09 patch) |
|---|---:|---:|
| Expected positive candidate skills | `44 / 51` | `51 / 51` |
| Ranked active jobs per candidate | `224` | `231` |
| Recognized canonical job roles (`0`–`60` recs) | `0 / 60` | `14 / 60` |
| Recommendations with assessable skill requirements | `19 / 60` | `38 / 60` |
| Positive numeric experience minima | `1 / 60` | `11 / 60` *(before RW09 fix)* |
| Retrieval-only recommendations | `40 / 60` | `15 / 60` |
| Warm recommendation median latency | `~16.17 s` | `1.67 s` |
| Unchanged warm `JobInterpretationCache` hits / misses / calls | Not cached | `231` hits / `0` misses / `0` calls |

### Additional seniority-filtered live observations (pre-RW09 patch)

- **Eligible & excluded pool:** Both filtered requests (**Frontend -> Junior** and **Flutter -> Internship/Junior**) retained `6` eligible jobs out of `231` (`225` excluded by seniority filters; all `6` returned listings had known Junior seniority; zero provider refreshes occurred).
- **Returned overlap & evidence:** Both candidates received the same `6` job identities in different candidate-specific orders; `0 / 6` had recognized canonical roles, `1 / 6` had assessable skill requirements, and `4 / 6` were `retrieval_only` for each candidate.
- **Cache & latency:** Frontend took `~0.423 s` and Flutter took `~0.375 s`; both recorded `6` interpretation-cache hits, `0` misses, and `0` interpreter calls.
- **Engineering conclusion:** Seniority filtering operated correctly on provider/title seniority metadata, but seniority compatibility alone does not establish occupational relevance when canonical roles or structured skill requirements are absent.

### Post-RW09 live Frontend EN verification (`CareerMatch_Final_RW09_Frontend_EN.zip`)

Following the RW09 remediation (`bilingual-2`) and a Streamlit process restart, the project owner manually repeated the live Frontend EN run without copying the diagnostic archive or raw job descriptions into the repository:

- **Archive & run configuration:** `CareerMatch_Final_RW09_Frontend_EN.zip` passed all `8 / 8` SHA-256 manifest integrity checks upon independent inspection. Configuration matched the unrestricted Frontend EN scenario (`legacy` matching profile, `legacy` ordering policy, Frontend Developer, `1` year of experience, unrestricted seniority, no live provider refresh, and `0` provider transport attempts).
- **Target defect verification (`jobicy:162100`):** `Product Engineer (all levels)` appeared at rank `2` with `relative_score=0.6689189189189189`, `minimum_years=null`, `experience_scope=uncertain`, `experience=[]`, `components.experience=null`, effective experience weight `0.0`, no negative qualification signals, and `interpretation_version=bilingual-2`. All `10` returned recommendations recorded `interpretation_version=bilingual-2`. The previous false `20.0`-year candidate experience minimum is eliminated in this live example.
- **Pool & cache diagnostics (cold process):** `231` active jobs were ranked and `10` returned. The E5 job-vector cache recorded `231` hits and `0` misses; the job interpretation cache recorded `0` hits, `231` misses, and `231` interpreter calls as expected on the fresh process. Total cold request latency was `50.65 s`, comprising `32.18 s` encoder initialization and `14.19 s` job interpretation (plus remaining stages). Because this was a cold-start process initialization, `50.65 s` must not be directly compared against prior warm request medians (`~16.17 s` initial / `1.67 s` final warm cache).

### Issue disposition (RW01–RW09)

| Issue | Scope & Finding | Final Status | Remaining Observation |
|---|---|---|---|
| **RW01** | ML/DL vs learning context isolation (Task 17-D) | **Verified closed** | Confirmed `51/51` positive extraction in live owner PDF run |
| **RW02** | Turkish false negation (`eksik kayıt` vs skill deficiency, Task 17-D) | **Verified closed** | Confirmed `8/8` on live TR Data Analyst CV |
| **RW03** | Canonical role recognition from decorated titles (Task 17-E) | **Verified closed for supported titles** | Live unrecognized titles remain `ROLE_UNKNOWN` (`46/60`) |
| **RW04** | Explicit seniority evidence & optional filtering (Task 17-E) | **Verified closed** | Validated on `231 -> 6` filtered live pools; independent of occupational fit |
| **RW05** | Bilingual skill & numeric experience extraction (Task 17-F) | **Verified closed (with RW09 attribution fix)** | Live assessable skills rose `19/60 -> 38/60`; sparse posts and implicit phrasing stay unassessable |
| **RW06** | Incomplete qualification evidence & opt-in policies (Task 17-G) | **Verified closed** | Retain `legacy` default pending any future human-judged live study |
| **RW07** | Bounded job interpretation caching (Task 17-H) | **Verified closed** | Confirmed `231` warm hits / `0` calls (`~1.67 s` warm median); post-RW09 cold run confirmed `bilingual-2` cache isolation (`0` hits / `231` misses) |
| **RW08** | PDF/DOCX validation coverage item from initial owner review | **Verified closed** | Both PDF and DOCX passed `51/51` controlled checks; live owner tests used PDF |
| **RW09** | Non-candidate (team/founder/employee) experience attributed as candidate requirement (originally confirmed on `jobicy:162100`, false `20.0` years giving Frontend `0.05`, ML `0.15`, Data Analyst `0.10`) | **Verified closed within tested scope** | Verified across `1,707` offline tests, synthetic cases, `231`-job `bilingual-2` cold live Frontend run, and `jobicy:162100` (`minimum_years=null`, `components.experience=null`); remaining 5 live candidates not re-run post-fix |

**RW09 Root Cause and Remediation:** In [experience_evidence.py](../src/careermatch/matching/hybrid/experience_evidence.py), the previous `NON_CANDIDATE` filter was line-start anchored (`^`), lacked mid-sentence employer/team/founder/client attribution (e.g., `"Our team includes new graduates and product leaders with 20 years of experience"`, `"Our founders have 15 years..."`, `"Ekibimizde 20 yıl deneyimli..."`), omitted Turkish dative/inflected `deneyime`/`tecrübeye` forms, suppressed entire mixed sentences before contrast subclause splitting, and over-rejected recruitment phrases (`"We are looking for..."`). The targeted fix splits contrast subclauses via `CONTRAST_SPLIT`, applies attribution checks in `_is_non_candidate_clause()` using `_fold()` normalization (preserving genuine candidate requirements in team contexts such as `"working in an engineering team"` and `"ekip çalışması deneyimine"`), never infers `0` years from open seniority levels (`all levels`), and increments `RequirementInterpreter.version` from `"bilingual-1"` to `"bilingual-2"` in [requirements.py](../src/careermatch/matching/hybrid/requirements.py) and [ranking.py](../src/careermatch/matching/hybrid/ranking.py) so cached `"bilingual-1"` entries holding false 20-year requirements are automatically bypassed.

## 11. Readiness, remaining limitations, and post-fix live scope

- **Academic delivery readiness:** **Ready for handoff.** Reproducibility, preserved historical integrity (`4/4 RC=0`), offline tests (`1,707` passing), Chrome + AppTest E5 validation, live Stage B owner observations (including post-RW09 live Frontend EN verification on `jobicy:162100`), privacy boundaries, and documentation are complete.
- **Documented skill-extraction and coverage limitations:** Conservative abstention on sparse postings (`ROLE_UNKNOWN`, unassessable skills when postings omit structured requirements, and unassessable technology-specific tenure when candidate CV tenure is absent) remains intentional. No independent human relevance ground truth was constructed on live postings.
- **Separate public multi-user deployment limitations:** Not production-hardened for public SaaS hosting: single-worker ranking queue (`max_workers=1`), process-local in-memory caches, host-bound runtime setup, and lack of OS-level multi-tenant egress sandboxing.
- **Live revalidation boundary after RW09 fix:** The corrected `bilingual-2` interpreter is verified across all `1,707` offline tests, synthetic RW09 negative/positive/mixed cases, cache-key isolation tests, the 17-passage comparison set, and the owner-verified `231`-job live Frontend EN re-run (`CareerMatch_Final_RW09_Frontend_EN.zip`, confirming `jobicy:162100` resolved). While `231` jobs were interpreted under `bilingual-2` in that live run, the other five candidate profiles have not been separately re-exported post-fix; optional manual re-checks can follow [Final Manual Acceptance Guide](FINAL_MANUAL_ACCEPTANCE_GUIDE.md).
