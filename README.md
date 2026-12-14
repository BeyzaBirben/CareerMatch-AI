# CareerMatch AI

CareerMatch AI helps a candidate explore jobs in English or Turkish. Upload a text-bearing CV, confirm which skills and roles to use, then inspect why an eligible posting appeared and which requirements have supporting evidence. The local academic prototype combines a Streamlit interface, PDF/DOCX parsing, sparse retrieval, pretrained multilingual embeddings and SQLite. The candidate controls the search.

![English Overview with the two local demo entry points](docs/assets/demo/overview.png)

## What problem does it address?

A keyword search can miss a related job described in another language. Semantic similarity alone can rank a posting highly even when the text provides little evidence about a specific requirement. CareerMatch retrieves with both approaches, checks freshness and permissions, then shows the relative score alongside its available evidence. Its research question is whether structured matching improves ranking on a shared, fully judged pool. Its engineering objective is to make the result inspectable without sending the CV to an inference service.

```mermaid
flowchart LR
  CV[PDF or DOCX] --> A[Local analysis]
  A --> C[Candidate confirms skills and preferences]
  C --> H[Hybrid ranker]
  J[Authorized or synthetic jobs] --> S[Fresh eligible SQLite pool]
  S --> H
  H --> E[Ranked jobs with evidence and gaps]
```

TF-IDF and multilingual E5 rank the same eligible jobs. Weighted reciprocal rank fusion combines their ranks. The production `legacy` profile combines retrieval, skill, experience and role evidence. Each card reports which components were available. Job vectors can persist across requests. Candidate uploads and candidate vectors stay outside the job database. [AI methodology](docs/AI_METHODOLOGY.md) · [System architecture](docs/ARCHITECTURE.md)

![Confirmed skills for a fictional English candidate](docs/assets/demo/skills.png)

![Expanded job evidence showing retrieval scores and effective weights](docs/assets/demo/evidence.png)

![Turkish results page showing relative score and available evidence](docs/assets/demo/matches-tr.png)

## Run locally

Start in a checkout containing the final hardening changes. Use Python 3.11 and a fresh virtual environment. On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --index-url https://pypi.org/simple pip==26.3 setuptools==84.2.1 wheel
python -m pip install -c constraints/lexical.txt -e ".[dev,baseline,evaluation]"
python -m streamlit run app.py --server.address 127.0.0.1
```

On Linux, create the environment with `python3.11 -m venv .venv` and activate it with `. .venv/bin/activate`. Overview opens without model files. For a quick command-line demonstration using a deterministic test encoder, run `python scripts/check_recommendations.py --demo --verify-equivalence`.

For **real CPU inference**, create a separate Python 3.11 environment, activate it, repeat the bootstrap command, then run:

```powershell
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
python -m pip install -c constraints/windows-cpu-py311.txt -e ".[baseline,embeddings]"
python -m pip check
python scripts/download_embedding_model.py
python scripts/smoke_embedding_model.py
python scripts/check_recommendations.py --demo --real-model --language tr --verify-equivalence
python -m streamlit run app.py --server.address 127.0.0.1
```

The explicit acquisition step obtains the reviewed E5 revision. In the browser select **Explore offline demo** for fictional postings and local E5. The repository includes synthetic training inputs. Acquisition of private research material is unnecessary. [Operator guide and troubleshooting](docs/SETUP.md) · [Six-minute bilingual demonstration](docs/DEMO_GUIDE.md)

For a controlled test, open **Test & Diagnostics Report** on **Job matches** and download the [diagnostic ZIP](docs/DIAGNOSTIC_REPORT_EXPORT.md). Use a fictional test code. Structured skills and preferences can identify a person even when CV text is omitted.

## What the evaluation showed

In the frozen exploratory study, 12 fictional candidate families ranked the same 20 jobs. Weighted RRF had the highest observed family-macro NDCG@5 (0.825296), followed by E5 (0.818807) and legacy (0.799853). Two experimental hybrids led on development data but fell below legacy here. The best exact requirement-group F1 was about 0.2326. All 335 reference decisions received AI-assisted review and zero received completed human review. The study supports comparison on this pool. Hiring outcomes and agreement with independent human reviewers remain unmeasured. [Six-method results, language directions and uncertainty](docs/ACADEMIC_EVALUATION_SUMMARY.md) · [Model decision](docs/FINAL_MODEL_DECISION.md)

On the tested Windows CPU, the warm median for 20 jobs was 87.2 ms over 20 cached requests. Three initialized full recomputations had a median of 260.2 ms. At the 500-job selection ceiling, three warm requests had a median of 465 ms with Top-K 10. These are service timings. Browser startup, cold models and sustained concurrency have separate costs. [Performance measurements](docs/FINAL_PERFORMANCE_SCALABILITY.md)

## Quality and privacy

```text
python -m pip check
python -m ruff check .
python -m scripts.run_offline_tests --collect-only -q
python -m scripts.run_offline_tests -q
python scripts/evaluate_exploratory.py self-test
```

The local lightweight suite has 1,350 tests. The 16-F Windows/Linux checks passed. Windows production-code coverage was 90.60% of statements and 82.97% of branches across 131 files. PDF/DOCX extraction uses PyMuPDF, python-docx and lxml. Pydantic validates contracts, HTTPX handles provider traffic, scikit-learn/SciPy implement lexical retrieval, and PyTorch with sentence-transformers runs E5 locally. [Current acceptance record](docs/FINAL_DELIVERY_CHECKLIST.md)

Jobicy integration retains source attribution, link and status checks. Lever and Greenhouse require authorized boards. External availability should always be checked at the original listing. The original CV dataset has unresolved licensing and provenance and is excluded from delivery. The pinned E5 model card declares MIT. Dependency and provider terms apply separately. No project-level license was found. Public distribution requires an explicit owner decision. [Dataset review](docs/DATASET_LICENSE_REVIEW.md) · [Model review](docs/EMBEDDING_MODEL_REVIEW.md) · [Provider review](docs/JOBICY_API_REVIEW.md)

## Repository and reading guide

| Start here | Purpose |
|---|---|
| [User guide](docs/USER_GUIDE.md) and [demo guide](docs/DEMO_GUIDE.md) | Walk through the eight pages, safe recovery and two fictional candidates. |
| [Project summary](docs/FINAL_PROJECT_SUMMARY.md) and [architecture](docs/ARCHITECTURE.md) | Engineering contribution, source inventory, data flow, limitations and future work. |
| [Methodology](docs/AI_METHODOLOGY.md) and [academic evaluation](docs/ACADEMIC_EVALUATION_SUMMARY.md) | Formulas, model selection and limits of the synthetic evidence. |
| [Setup](docs/SETUP.md), [CI and reproducibility](docs/FINAL_REPRODUCIBILITY_CI.md) and [dependency security](docs/FINAL_DEPENDENCY_SECURITY.md) | Install, test, distinguish runtime identities and reproduce historical verification. |
| [Release readiness](docs/FINAL_RELEASE_READINESS.md) and [delivery checklist](docs/FINAL_DELIVERY_CHECKLIST.md) | Local acceptance, public-deployment blockers and owner decisions. |

`app.py` launches the UI. `src/careermatch/` contains application packages, `configs/` contains shareable policies, `constraints/` pins reviewed runtime components, `scripts/` contains explicit acquisition, demonstration and evaluation entry points, and `tests/fixtures/` contains public synthetic fixtures. Local weights, job databases, raw research results and browser traces stay outside Git.

Priority future work includes independent human annotation, stronger contextual requirement extraction and resource-isolated parsing. Public or sustained multi-user deployment remains blocked.
