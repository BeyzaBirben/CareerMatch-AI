# Candidate user guide

Start the local server from the approved CPU environment with `python -m streamlit run app.py --server.address 127.0.0.1`. Open the loopback URL printed by Streamlit. Use **Language / Dil** in the sidebar to choose English or Türkçe. Job titles and quoted source evidence retain their original language. [Installation and source modes](SETUP.md)

| English navigation | Türkçe | What to do |
|---|---|---|
| Overview | Genel bakış | Choose **Explore offline demo** to try real local E5 on fictional jobs. The sidebar also offers a test-encoder demo suitable for lightweight installation. |
| Resume analysis | CV analizi | Upload a text-bearing PDF or DOCX and choose **Analyze resume** / **CV’yi analiz et**. Read the status and warnings before continuing. |
| Skills & profile | Beceriler ve profil | Inspect detected skills by category and the evidence in the document. Accept the skills you want to use, explicitly confirm additional skills you can support and exclude misleading detections. |
| Job preferences | İş tercihleri | Choose target roles, supply known general experience, set country or city, Remote only, employment type, optional seniority levels, listing age, result count and explanation language. Confirm the preferences. |
| Job matches | İş eşleşmeleri | Generate matches. Review the returned pool, cards, source state, available weight, component evidence and explanation. |
| Skill gap analysis | Beceri açığı analizi | Compare matched required and preferred skills with requirements lacking candidate evidence. Only assessable jobs contribute to the corresponding counts. |
| System status | Sistem durumu | Inspect the selected source, database state, stored listings and synchronization status. Demo synchronization is simulated. |
| Methodology | Yöntem | Read how lexical and semantic ranks, evidence availability and relative scores are combined. |

## Upload and correct a profile

The effective upload limit is at most 5 MiB and may be lower under the operator's settings. Defaults include 30 PDF pages and 200,000 extracted characters. A password-protected file, unsupported type, malformed archive or oversized upload can be rejected. A scanned image may open as a PDF yet contain no extractable text. Supply a searchable PDF or a DOCX containing selectable text. The application has no OCR. Replace a failed upload with a valid document and analyze again. Prior results are invalidated when the candidate changes.

A detection records what the parser found. A candidate confirmation records what the candidate chose to use. Exclude incidental technologies and check learning or ambiguous mentions. Leave unknown experience blank. An explicitly known zero can affect scoring differently.

## Filter by seniority

On **Job preferences** / **İş tercihleri**, leave seniority empty to see all otherwise eligible postings. Choose specific levels to limit the pool. Choose **Unknown seniority** / **Kıdemi bilinmiyor** to include postings with no resolved level. Postings with conflicting evidence are excluded whenever a seniority filter is active. If the filter returns no results, review the selection before confirming and generating matches again.

Open **Match details** / **Eşleşme ayrıntıları** to see the recognized role, comparison with selected roles, title and provider seniority, conflicts and numeric experience. A categorical seniority label gives no numeric minimum. [Seniority evidence and examples](REAL_WORLD_ROLE_SENIORITY_VALIDATION.md)

## Read a result

A score of 1.0000 ranks a job strongly on the available components in this pool. Read **available weight** alongside it. For example, 0.5000 available weight can mean that retrieval alone supported the result. Expand the card to see retrieval scores, configured/effective weights, required and preferred groups, reasons and limitations. A missing skill means this profile supplied insufficient evidence. Alternative groups count once.

The requested count is a maximum. Eligibility, permission, geography and freshness can reduce it. Remote work can still be restricted to particular countries. Check the original authorized listing via the displayed source link before acting. Synthetic demo postings are examples. Their titles and source-like IDs do not establish a currently open vacancy.

## Download a diagnostic report

After generating matches, expand **Test & Diagnostics Report** / **Test ve Tanılama Raporu** below the results. Enter a nonpersonal code such as `01_Backend_EN`, press Enter and select **Download diagnostic report (.zip)** / **Tanılama raporunu indir (.zip)**. Country and city require opt-in. Only synthetic demo descriptions are eligible. Open `summary.md` first.

For a failed analysis use the same section on **Resume analysis** / **CV analizi**. Empty and failed searches still have a report on **Job matches**. If the snapshot expired, generate matches again. Share only with authorized reviewers. Structured skills and preferences can identify someone. Clearing a session cannot recall a download. [Archive contents, permissions and troubleshooting](DIAGNOSTIC_REPORT_EXPORT.md)

## Change, clear or recover

* Edit and reconfirm preferences before regenerating results. A changed pool or an expired observation can remove displayed cards and gaps. Generate again with the retained profile when fresh eligible jobs are available.
* Replace the upload to start a new analysis. **Clear candidate data** / **Aday verilerini temizle** clears that browser session's candidate state. Other sessions and the job-only cache have separate lifetimes.
* If the local E5 model is unavailable, ask the operator to verify the approved revision. For a lightweight rehearsal select the test encoder. Its synthetic scores have no model-evaluation interpretation.
* An empty pool, unavailable provider, expired listing and inaccessible database have different remedies. Check System status, active filters, source permissions and freshness. The operator guide covers storage and model recovery. The isolated demo works without external job discovery.

CareerMatch supports candidate exploration. It does not submit applications, verify credentials, predict hiring probability or certify an employer's availability. [Six-minute walkthrough](DEMO_GUIDE.md)

## Read requirement and experience evidence

Open **Match details** / **Eşleşme ayrıntıları** to inspect mandatory and preferred groups, unresolved mentions and experience evidence. A group such as Python / Java accepts either skill. An explicit zero, a preferred duration and missing evidence are separate observations. The application compares a known candidate duration with an explicit general minimum. Technology-specific tenure remains unavailable when the candidate supplies only total experience. [Requirement and experience examples](REAL_WORLD_REQUIREMENT_EXTRACTION_VALIDATION.md)

## Read qualification evidence level and ordering policy

Each match card displays its qualification evidence level alongside **Relative ranking score** / **Göreli sıralama puanı** and **Available component weight** / **Kullanılabilir bileşen ağırlığı**, separating missing evidence from explicit experience shortfalls or unsupported mandatory skills. **Job preferences** / **İş tercihleri** keeps `Legacy (default)` selected; experimental ordering policies show a separate ordering score and legacy rank without altering the underlying hybrid score. [Evidence-aware ranking validation](REAL_WORLD_EVIDENCE_AWARE_RANKING_VALIDATION.md)

**Latest request diagnostics** / **Son istek tanılama bilgileri** and **System status** / **Sistem durumu** display the shared **Job interpretation cache** / **İlan yorumlama önbelleği** counters separately from **Job embedding cache** / **İlan vektörü önbelleği**. Clearing candidate session data removes only candidate-specific files, skills, preferences, and results while keeping reusable non-personal job interpretations intact. [Interpretation cache validation](REAL_WORLD_JOB_INTERPRETATION_CACHE_VALIDATION.md)
