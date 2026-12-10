# Final project summary

CareerMatch AI is a local, bilingual research prototype for candidates comparing their own skills with job requirements. A user can move from a CV to a confirmed set of preferences, inspect a bounded list of eligible jobs, and trace each relative score back to the available evidence. The same service powers the Streamlit pages, CLI demonstration and controlled integration tests.

## Engineering and research contribution

The project integrates established methods into a reproducible candidate-facing workflow. The skill taxonomy and role catalog supply rule-based interpretation. The candidate can correct those observations. Sparse TF-IDF supplies lexical retrieval and pretrained multilingual E5 supplies semantic representations. Rank fusion combines orders from the two channels. A structured layer scores assessable requirements and carries uncertainty into the explanation. Source permissions, geographical eligibility and a final freshness check determine which results may reach the screen.

The application engineering contribution includes local inference, per-session candidate state, durable job-only caching, permission-aware provider adapters and recovery from invalid input, unavailable models and obsolete results. The research contribution is the comparison of six methods on common pools with explicit references, saved predictions, uncertainty estimates and a documented negative transfer result. The project uses existing TF-IDF, cosine, E5 and RRF techniques. [Methodology](AI_METHODOLOGY.md) · [Evaluation summary](ACADEMIC_EVALUATION_SUMMARY.md)

## Implementation inventory

| Location or entry point | Responsibility and status |
|---|---|
| app.py and src/careermatch/ui | Eight bilingual pages, session workflow, shared resources and stale-result invalidation. [Page guide](USER_GUIDE.md) |
| config.py, contracts and schemas | Typed settings, input boundaries, evidence, candidate/job identity and result contracts. |
| parsing, skills and planning packages | Validate PDF/DOCX, extract and normalize text, match contextual skill aliases, retain evidence spans, suggest roles and build confirmed search plans. [Parsing](CV_PARSING.md) · [Extraction](SKILL_EXTRACTION.md) · [Planning](CANDIDATE_QUERY_PLANNING.md) |
| services | CandidateService.analyze_resume and RecommendationService.recommend. ModelResources loads the approved lexical representation and shares model initialization and locks. |
| matching, matching/embeddings and matching/hybrid | Lexical training-only artifact fallback, E5 acquisition and offline loading, rank fusion, structured evidence and explanation. Legacy is the default. The two experimental profiles remain selectable for research. |
| providers and providers/jobicy | Jobicy adapter for controlled feed discovery and status. Lever and Greenhouse adapters require approved configured boards. The shipped board catalog enables no unauthorized boards. [Provider interfaces](PUBLIC_JOB_PROVIDERS.md) |
| storage | SQLite repository, status observations, permission checks, bounded retention, synchronization and job embeddings. The default active-status TTL is six hours, the target synchronization interval four hours and the minimum interval one hour. The ranker selects at most 500 eligible jobs. [Storage](JOB_STORAGE.md) · [Cache](EMBEDDING_CACHE.md) |
| data and evaluation | Dataset audit and licensing gates, common-pool metrics, frozen research inputs, model comparisons and reporting. The original CV dataset remains restricted. |
| configs and constraints | skills_taxonomy.json, job_roles.json, job_boards.json, jobicy.json, storage.json and recommendation.json drive the application. quality_protocol.json and versioned freeze manifests bind research. lexical.txt and windows-cpu-py311.txt select reviewed library versions. |
| tests/fixtures | Public synthetic dataset, skills, TF-IDF, hybrid and quality examples. Raw CVs, historical private references, model weights, SQLite files and generated vectors are excluded. |
| scripts | check_recommendations.py for isolated demo, download_embedding_model.py and smoke_embedding_model.py for explicit model setup. evaluate_tfidf.py, evaluate_embeddings.py and evaluate_hybrid.py cover model comparisons. benchmark_final_performance.py and benchmark_final_diagnostics.py support measured engineering workloads. |
| Verification and CI | run_offline_tests.py installs a loopback-aware test boundary. evaluate_model_quality.py and evaluate_exploratory.py verify historical records in the preserved environment. verify_restored_result.py supports relocation. ci.yml checks lightweight Windows/Linux, while embedding-validation.yml is explicitly triggered. |

## Performance and reliability

16-E tested one local Windows CPU worker with synthetic jobs and an approved E5 encoder. Cold 20-job requests with empty vector storage took a median of 6.5754 s across three fresh processes. A fresh process with stored vectors took 6.265 s including 6.120 s of model initialization. Twenty warm cached requests had a median of 87.2 ms, compared with 260.2 ms for three initialized recomputations (2.98× speedup, 66.49% reduction). The scale study used three warm observations per pool and Top-K 10. At 500 selected jobs the warm median was 465 ms, and a 501-job pool omitted one job. A separate process probe measured 5.641 CPU seconds for ranker initialization, with private commit moving from 1,416.8 to 2,773.3 MiB. The 500-job database grew from 1,171,456 to 2,306,048 bytes after storing vectors.

Thirty distinct candidates succeeded with 600 job-cache hits. Working set rose from 859.0 to 861.2 MiB in that sequence. Short waves of one, two and four clients agreed with sequential references. At four clients the maximum queue wait was 0.241 s. Locks serialize ranking. A separate combined run exceeded its 3 GiB private-commit diagnostic budget and stopped. The experiments establish bounded local behavior, including tested recovery from invalid inputs and stale snapshots. They leave sustained capacity and long-lived memory behavior open. [Performance and scaling](FINAL_PERFORMANCE_SCALABILITY.md) · [Recovery results](FINAL_RELIABILITY_TEST_RESULTS.md)

## Limitations and future work

| Boundary | Evidence and next research or engineering question |
|---|---|
| Scientific | Twelve fictional candidate families share 20 job families. Labels received AI-assisted review, no completed human review and no independent agreement estimate. One historical title repeats. Cross-language conceptual overlap needs independent adjudication. Requirement extraction peaked near 0.2326 exact-group F1. Broader human annotation, experience interpretation and an RRF-plus-explanation comparison require a new untouched study. |
| Data and providers | The original CV dataset lacks resolved provenance and redistribution rights. Jobicy covers a bounded feed, remote geography can be ambiguous, and listings can close. Other boards need explicit authorization. Future sources need separate approval. |
| Model and runtime | No OCR or E5 fine-tuning. Scores are relative. Candidate-specific pools are bounded. Tiny cross-platform cosine differences changed one near-tie order. Keep caches isolated by host/runtime. A B12 dependency migration needs separate acceptance. |
| Deployment | H04 concerns native PDF allocation before application checks can finish. H07 covers serialized ranking and unverified sustained load. Stronger worker isolation, memory governance and duration testing are prerequisites for public service. Recovery on a separate physical device and acceptance on a new presentation machine require owner verification. |

The prototype has demonstrated bilingual workflows and inspectable results. Real-world hiring outcomes and user comprehension remain open. [Release boundaries](FINAL_RELEASE_READINESS.md) · [Delivery checklist](FINAL_DELIVERY_CHECKLIST.md)
