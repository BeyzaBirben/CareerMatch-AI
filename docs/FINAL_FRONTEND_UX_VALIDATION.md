# Frontend and UX validation

1 December 2026 · Streamlit 1.67.0 · production profile `legacy`. The eight-page bilingual application uses local assets and native Streamlit controls. The original findings remain in the [16-A issue register](FINAL_ISSUE_REGISTER.md). The [browser run record](FINAL_BROWSER_TEST_RESULTS.md) identifies which checks used Chrome, AppTest and the service.

## Findings and decisions

| Finding | Before | Current behavior |
|---|---|---|
| **H05 · P3** | In two failing EN/TR replacement tests, the image-only PDF parser identified OCR as necessary, while CandidateService forwarded only `NO_EXTRACTABLE_TEXT`. | The service carries the parser's structured warnings alongside the error code. Both languages explain the text-extraction requirement and suggest a searchable PDF or DOCX. The failed analysis has no profile, previous preferences or results. No OCR was added. |
| Connected-tab freshness, identified in the 16-A test matrix without a separate issue ID | In Chrome, advancing the isolated clock by seven hours and leaving the results open for 32 seconds left expired cards on screen. Redrawing the original page would check them. | Only a displayed, valid snapshot on Matches or Skill gap starts a 15-second Streamlit fragment. It compares expiry deadlines and the selected local pool fingerprint. The exact deadline is stale. On invalidation one full rerun removes cards or charts, updates the sidebar and stops the timer. Candidate and preferences survive. Regeneration requires an explicit action. |
| Accessibility and session feedback | Main captions used 0.60 opacity. Composite contrast measured 3.96:1. A completed request could leave the sidebar showing confirmed preferences, and a failed scan showed a ready-to-analyze state beside a disabled button. | The caption override targets the Streamlit caption container. At 0.85 opacity the same pair gives 8.57:1. Stage text is populated after rendering. Failed uploads prompt for a replacement. |
| Academic and diagnostic copy | Methodology described evaluation as future work. TF-IDF initialization warnings had no localized recovery action. The detail panel showed nominal weights alone. | Methodology uses the published aggregate results and limitations. Typed lexical errors have separate EN/TR guidance. Both configured and effective weights can be inspected. |

A subsequent two-context Chrome run also exposed a source-selection callback race. When demo selection and a language change arrived together, the callback read the new language's widget key before that widget existed. A combined-event AppTest reproduced the same exception. The source callback now reads the key of the control that emitted the event, so both selections reach the next render.

## The eight pages

| Page | Behavior assessed or revised |
|---|---|
| Overview | Primary analysis and offline demo actions remain separate. The workflow and feature cards introduce bilingual PDF/DOCX evidence, local session processing, semantic matching and coverage. Opening the page does not construct a ranking service. |
| Resume analysis | Explicit analysis, configured limit, safe failure and replacement. OCR advice accompanies image-only input. Blank or corrupted files do not imply a successful analysis. Diagnostic codes remain available in an expander. The parser suite covers multi-page, two-column, protected, invalid and first-excess-byte inputs. |
| Skills and profile | Canonical skills are counted once per category. Decisions remain explicit. Detected, accepted, additional, excluded, learning, negated and ambiguous states remain separate. A bounded plain-text excerpt around each displayed mention gives context. No detections has its own guidance. |
| Job preferences | User-selected roles, optional experience (including zero), job filters, top K and explanation language remain editable without uploading again. Geography guidance explains missing evidence and work authorization. Edits invalidate previous results and require confirmation. |
| Job matches | Cards identify source, original title and employer, relative rank score, evidence coverage, geography and observation time. Synthetic postings lack an operational application link. A retrieval-only result retains its limitation. Expanders preserve raw signed cosine, fusion, assessed and unavailable components, configured/effective weights, alternative groups, evidence and service explanation. |
| Skill gap | Returned, assessable and unassessable counts appear together. Every bar uses jobs with assessable skill requirements as its denominator. Within a category a job contributes once per requirement label. Supported alternatives form one group, and unsupported alternatives retain the service's group label. An empty gap list cannot establish qualification. |
| System status | Application stage, source permissions, local observations, refresh history and next permitted sync are separate from model initialization and job-vector cache state. File presence and initialization are distinguished. Current-session model failure and the actual profile are exposed without printing an exception or private path. |
| Methodology | Local pipeline, lexical/semantic retrieval, weighted RRF (.40/.60, k=10), legacy weights (.50/.35/.10/.05), evidence and skill gaps. The six published exploratory NDCG@5 values are shown to six decimals. RRF led overall. Legacy led among hybrids and retained structured explanations. |

The academic panel states 12 synthetic candidate families, 20 shared job families, AI-assisted authorship and annotation, 335/335 AI review and 0/335 completed human review. Independence was false, agreement unmeasured and hiring effectiveness undemonstrated. The UI uses approved aggregates from the [academic summary](ACADEMIC_EVALUATION_SUMMARY.md) and [model decision](FINAL_MODEL_DECISION.md).

## Reliability and privacy boundaries

Current-snapshot checks only read local observations and the bounded selected pool. They do not call the recommendation, encoder or provider synchronization methods. An unchanged snapshot needs no full rerun. The two views share session-local invalidation. Closing, expiring, revoking, editing or removing a selected job invalidates the saved snapshot. An unavailable store also hides the results. A sleeping device, a suspended tab or a disconnected browser can delay a timer; the next connected check or page redraw revalidates. Local observations describe the last stored check, not continuous employer confirmation.

Interface language can change independently of the saved explanation language. Skill identifiers, original job content and user evidence retain their source language. Built-in Streamlit and Chrome controls, file chooser labels and machine codes may follow framework or browser locale. No external translation or model request is needed for a label change.

Temporary demo storage holds only permitted job data and job vectors. UI titles and chart labels are escaped, employer names and evidence snippets use plain-text rendering, and original links pass the existing validated Jobicy URL policy. Clearing a session releases application references; physical memory erasure is outside the contract. Browser coverage, assistive technology limitations and the remaining release checks are documented in the [test results](FINAL_BROWSER_TEST_RESULTS.md).
