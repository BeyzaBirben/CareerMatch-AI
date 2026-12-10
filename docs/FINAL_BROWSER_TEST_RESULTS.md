# Final browser test results

1 December 2026. Windows x64 build 26200, Chrome 158.0.8127.37, Streamlit 1.67.0 and Python 3.11.9. Playwright Core drove the installed Chrome in headless mode. The repository's temporary demo database, synthetic postings, generated English PDF and Turkish DOCX, mocked discovery and approved local CPU encoder exercised the ordinary application pages. Only the verification entry point installs the deterministic clock and recording service.

## Reproducing the connected-tab run

Run this PowerShell setup from the repository root in both terminals. Set `CM_PLAYWRIGHT` to the installed playwright-core directory if its location differs. Set the clock to zero before starting the server.

```powershell
$py = (Resolve-Path .venv\Scripts\python.exe).Path
$env:PYTHONPATH = (Get-Location).Path
$env:CM_UI_CLOCK = '1'
$env:CM_UI_PORT = '8564'
$env:CM_CHROME = Join-Path $env:ProgramFiles 'Google/Chrome/Application/chrome.exe'
$env:CM_PLAYWRIGHT = Join-Path $env:LOCALAPPDATA 'Programs/Antigravity IDE/resources/app/node_modules/playwright-core'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
```

Start the isolated server in the first terminal.

```powershell
New-Item -ItemType Directory -Force artifacts/final-ui | Out-Null
[IO.File]::WriteAllText((Join-Path $PWD 'artifacts/final-ui/clock.txt'), '0')
& $py -B -m streamlit run scripts/verify_streamlit_demo.py --server.address=127.0.0.1 --server.port=8564 --server.headless=true --server.fileWatcherType=none
```

After the local health endpoint returns `ok`, run the browser driver in the second terminal. Stop the server after the driver exits.

```powershell
node scripts/verify_streamlit_ui.cjs
```

## What the browser and integration tests measured

| Surface | Observation |
|---|---|
| Before-change run | All eight pages opened and 11 stable screenshots were saved. Seven hours of simulated time and 32 seconds on the connected results page left expired cards visible. The diagnostic driver later exited 1 because its final cleanup looked for a Skill gap message on Matches. The earlier observation and images precede that failed assertion. |
| English recommendation | Three service titles and all six card numbers matched the recorded response exactly. Backend Developer scored 1.0000 with 0.9000 available weight, Platform Engineer scored 0.9167 with 0.5000, and Editorial Assistant scored 0.5077 with 0.5000. A relative score orders this pool. Available weight describes which ranking components had evidence. |
| Model and provenance | The isolated service reported `legacy`, `local_e5` and revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. The UI marked the postings as synthetic. The job-only vector check passed and the database dump did not contain either synthetic upload marker. |
| Errors and recovery | An image-only PDF reached localized OCR advice in Chrome. EN/TR AppTests also replaced an already valid resume with a scan and checked the absent profile, result, and replacement prompt. Parser and application tests cover invalid and oversized replacements, effective limits and protected PDFs. Service/AppTests exercise empty pools, stale or changed pools and typed failures, including lexical initialization warnings. |
| Passive expiry | The controlled clock advances from 0 to 25,200 seconds while Matches remains open. Cards disappear and Skill gap shows a stale notice. Explicit regeneration reuses the existing profile and preferences. Deterministic tests separately cover the exact deadline, closure, revocation, changed text and deletion. |
| Navigation and localization | Overview, Resume analysis, Skills and profile, Job preferences, Job matches, Skill gap, System status and Methodology retain their localized headings. Original job titles and evidence retain their original language. Label changes and page navigation preserve confirmed decisions. |
| Interaction and rendering | Page-specific headings, language and unique content, the absence of stale elements, anchor visibility, fonts and identical consecutive screenshots gate capture. Keyboard checks cover Enter, arrows and Escape, focus retention, dropdown readability, and mobile sidebar reopening. Intermediate failures identified a localized role selector, an edit/confirmation timing assumption and a real callback race when language and source changed together. |

### Final two-context result

The full driver exited **0 in 81.48 seconds**. Two isolated Chrome contexts held distinct uploads and decisions. The English PDF workflow returned three jobs. The Turkish DOCX workflow accepted SQL, selected a target role and requested a single result with a Turkish service explanation. Changing the requested count required a fresh confirmation. The second ranking returned Backend Developer (0.9352, available weight 0.9000) and Data Engineer (0.8333, available weight 0.5500).

At the second seven-hour clock advance, one connected context showed Skill gap and the other showed Matches. Both showed the stale notice within the driver's 45-second deadline. The charts and cards disappeared and the monitored recommendation record's modification time stayed constant. Explicit regeneration restored the first context's three items. Both contexts displayed only their own synthetic upload markers. Invalid replacement, clearing, changing source and reloading the second context left the first context's three results accessible. After clearing the first context, Skill gap displayed its empty state. The browser observed no page error or external HTTP(S) request during the completed run.

## Responsive and accessibility observations

| Chrome window or CSS viewport | Result |
|---|---|
| 1440 × 1000 | Desktop workflow, details, warnings, status, methodology and two language views. |
| 1024 × 1024 and 768 × 1024 | Preferences, matches, component details and gap charts fit horizontally. The long bilingual title and employer each had zero measured overflow. |
| 390 × 844 and 320 × 844 | The same checks passed with sidebar collapse/reopen. The 390-pixel results capture shows the card layout. |
| 1440 × 1000 at real 200% Chrome zoom | Separate disposable persistent Chrome profile with `partition.default_zoom_level.x = Math.log(2) / Math.log(1.2)`. Overview and Resume analysis each measured 711 CSS pixels of inner and scroll width at device pixel ratio 2. Keyboard activation navigated between them. |

A separate Chrome run at 320 × 844 opened the profile evidence expander for a synthetic PDF containing the canonical skill Object-Oriented Programming and literal `<b>sample</b>` text. The text remained visible without creating a bold DOM element. The profile and the methodology page with all six published scores fit horizontally. This check exited 0 in 7.27 seconds.

The sampled dropdown text measured 10.25:1 in the sidebar and 13.59:1 in the main content. Main captions measured 3.96:1 at the original 0.60 opacity and 8.57:1 at 0.85 on the sampled background. Chrome exposed a 3.2-pixel keyboard focus ring on the sampled action. Native widget language can depend on the browser. No local axe or screen reader was available. The review covered representative WCAG 2.2 AA checks on desktop Chrome. Screen-reader announcements, other browser engines, physical mobile devices and background-tab suspension remain unverified. A sleeping or disconnected browser can only refresh after execution resumes.

## Screenshot inventory

The local, Git-ignored folder `artifacts/final-ui/before/` contains 11 baseline images. The 14 final synthetic images are in `artifacts/final-ui/after/`. Names below have a `.png` extension.

| View | Final filenames |
|---|---|
| English desktop workflow | `01-overview`, `02-resume`, `03-profile`, `04-preferences`, `05-matches`, `06-details`, `07-gaps`, `08-status` |
| Turkish methodology and entry/results | `09-methodology`, `10-turkish-overview`, `11-turkish-results` |
| Narrow viewport and errors | `12-mobile-results` (TR), `13-ocr-warning` (EN), `14-stale-results` (TR) |

## Regression commands

```powershell
& $py -B -m pytest -q tests/unit/ui
& $py -B -m pytest -q tests/integration/test_app.py
& $py -B -m pytest -q tests/integration/test_streamlit_app.py
& $py -B -m pytest -q tests/integration/test_resume_parsing.py
& $py -B -m pytest -q tests/integration/test_recommendation_pipeline.py
& $py -B -m pytest -q tests/integration/test_experimental_profile.py
& $py -B -m pytest --collect-only -q
& $py -B -m pytest -q
& $py -B -m ruff check .
& $py -B -m pip check
git diff --check
git diff --cached --exit-code
git branch --show-current
git status --short
```

| Local check | Count or result | Seconds | Exit |
|---|---:|---:|---:|
| UI units | 6 passed | 3.57 | 0 |
| Application entry point | 1 passed | 4.73 | 0 |
| Streamlit integration | 31 passed | 21.73 | 0 |
| Resume parsing integration | 9 passed | 2.69 | 0 |
| Recommendation pipeline | 36 passed | 19.55 | 0 |
| Experimental profile integration | 12 passed | 10.54 | 0 |
| Full collection | 1,348 collected | 5.23 | 0 |
| Full regression | **1,348 passed** | **78.46** | **0** |
| Ruff | Passed | 0.14 | 0 |
| pip check | Dependencies satisfied | 1.69 | 0 |

Times are pytest's reported durations and elapsed process time for Ruff and pip. Before the OCR fix the two focused replacement cases failed in 4.85 seconds. Before the source callback fix the combined-event regression failed in 5.59 seconds. Both defects are covered by the passing Streamlit group.

The offline group invoked `pytest.main(["-q", *targets])` with the six targeted paths above plus `tests/unit/test_pdf_parser.py`, `tests/unit/test_docx_parser.py`, `tests/unit/test_resume_validation.py` and `tests/integration/test_storage_status_renewal.py`. Its self-tested Python audit hook allowed loopback DNS and IPC and rejected external DNS, connect and send events. The group passed 171 tests in 41.54 seconds with zero external events and exit 0. The browser entry point used the same network boundary and the browser driver intercepted external HTTP(S). These controls cover the instrumented processes and APIs. Operating-system traffic and native code do not have system-wide egress instrumentation.

The detached historical interpreter repeated all four commands in the [reproduction procedure](HISTORICAL_REPRODUCIBILITY.md). All returned 0 before changes and at final verification. The 310 detached tracked files, both frozen input and result inventories, both model directories, lexical artifact, model manifests and production configuration matched their recorded identities. No private scoring was run.

The final Git whitespace and staged-diff checks returned 0. The branch remained `feature/final-hardening` at `3e48f2c747c0c062d17e5403a465f6d13bf223ae`. The initial 17 tracked modifications and nine untracked reports grew to 22 tracked modifications and 12 untracked files across Tasks 16-A through 16-D. The index stayed empty. Both screenshot directories, logs and runtime diagnostics are Git-ignored. Python tokenization found zero comments on added source lines.
