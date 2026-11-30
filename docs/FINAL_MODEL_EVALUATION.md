# Task 15 model evaluation

The original Task 15-A study below describes experimental-1.1.0. For the subsequent fixed-weight comparison, corrected evaluation runner, operational coverage and selected freeze, see [Task 15-B.1](TASK_15B1_CORRECTIVE_HARDENING.md). Independent evaluation awaits separately authored and reviewed data.

**Stage A. Synthetic development results. Independent final evaluation pending.** Keep the production default on the legacy profile. The development-selected experimental profile merits independent review. Its estimated gain is conditional on these authored examples, this shared job pool and development-time model selection.

## Reference and populations

The initial branch was `feature/model-evaluation` at `a3e87448910efcf03634c87afa06c244710b0b10`, the merged Task 14 revision. The original matching configuration uses lexical/semantic RRF 0.40/0.60 with k=10 and retrieval/skills/experience/role 0.50/0.35/0.10/0.05. The original taxonomies are 1.0.0. TF-IDF uses the approved training corpus and E5 uses the locally available revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`.

| Historical shared reproduction | P@3 | R@3 | MRR | NDCG@3 |
|---|---:|---:|---:|---:|
| TF-IDF | 0.533333 | 0.900000 | 0.733333 | 0.777522 |
| E5 | 0.533333 | 0.900000 | 0.850000 | 0.863093 |
| Hybrid | 0.533333 | 0.900000 | 0.850000 | 0.861377 |

On the prior Task 09 development set (24 candidates, 240 pairs), the legacy hybrid reproduced P@3 0.458333, R@3 0.791667, MRR 0.885417, NDCG@3 0.824628 and NDCG@5 0.859382. The historical neutral variant yielded P@3 0.472222 and R@3 0.812500. The historical assessments use their original positive-grade convention.

The new development set contains 16 fictional candidates in 16 families (8 English, 8 Turkish), 20 job descriptions in 20 families (10 per language) and 320 explicit judgments. Grade counts for 0/1/2/3 were 234/45/22/19. There were 0 full pools with zero binary-relevant jobs. The 14 candidate role preferences include software, data, cloud, mobile and testing work. Each candidate sees the same eligible pool. Extraction has 32 passages in 14 families, 26 titles in 20 families and 20 experience examples in 6 families. Multiple examples exercise the same linguistic rule. All development text and labels are AI-authored. The planned larger counts and independent human review have yet to be achieved.

## Ranking and language

Binary relevance is grade ≥2. NDCG uses all four grades. The table gives candidate-family means. A/B/C use the original query, D is the original hybrid, E uses the enhanced rules with original weights. All 16 D orders exactly matched the previously saved reference orders, including all 20 positions.

| Model | P1 | P3 | P5 | P10 | R3 | R5 | R10 | MRR | NDCG3 | NDCG5 | NDCG10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_tfidf | 0.8750 | 0.5000 | 0.3875 | 0.2375 | 0.6448 | 0.7719 | 0.9250 | 0.9271 | 0.7444 | 0.7670 | 0.8002 |
| B_e5 | 0.8750 | 0.4375 | 0.3250 | 0.2125 | 0.5854 | 0.6781 | 0.8521 | 0.9187 | 0.7083 | 0.7320 | 0.7893 |
| C_rrf | 0.8750 | 0.4583 | 0.3625 | 0.2500 | 0.5875 | 0.7406 | 0.9875 | 0.9219 | 0.6908 | 0.7535 | 0.8168 |
| D_legacy | 0.9375 | 0.5417 | 0.4125 | 0.2437 | 0.6917 | 0.8344 | 0.9719 | 0.9688 | 0.7863 | 0.8194 | 0.8570 |
| E_enhanced | 1.0000 | 0.6250 | 0.4625 | 0.2500 | 0.7854 | 0.9281 | 0.9875 | 1.0000 | 0.8900 | 0.8960 | 0.9096 |
| weights_1 | 1.0000 | 0.6042 | 0.4625 | 0.2500 | 0.7646 | 0.9281 | 0.9875 | 1.0000 | 0.9050 | 0.9128 | 0.9302 |

Semantic retrieval alone scored below TF-IDF on pooled NDCG@5. Fusion exceeded semantic retrieval. Both hybrids exceeded fusion. Within-language restricted pools have separate ideal rankings. Each direction contains eight candidates and ten jobs per candidate. These columns describe a different task from ranking all twenty jobs at once.

| Candidate → job | A | B | C | D | E | Selected |
|---|---|---|---|---|---|---|
| en → en | 0.7693 | 0.8975 | 0.8916 | 0.9322 | 0.9237 | 0.9400 |
| en → tr | 0.6519 | 0.7071 | 0.7690 | 0.7214 | 0.7751 | 0.7397 |
| tr → en | 0.8684 | 0.9223 | 0.9382 | 0.8427 | 0.9035 | 0.9113 |
| tr → tr | 0.8602 | 0.8180 | 0.8236 | 0.8362 | 0.8617 | 0.9204 |

The weakest selected direction was English → Turkish. On that subset original-weight E exceeded the selected vector. Family-level effects also varied.

## Ablation, selection and uncertainty

| Development contrast | NDCG@5 | Recall@10 |
|---|---|---|
| clean_tfidf | 0.7670 | 0.9250 |
| clean_e5 | 0.7442 | 0.8000 |
| clean_rrf | 0.7825 | 0.9563 |
| no_skills | 0.8005 | 0.9563 |
| no_experience | 0.9018 | 0.9875 |
| no_role | 0.8875 | 0.9875 |
| legacy_query | 0.8898 | 0.9875 |
| legacy_roles | 0.8960 | 0.9875 |
| legacy_requirements | 0.8181 | 0.9719 |
| no_lexical | 0.8420 | 0.9437 |
| no_semantic | 0.8759 | 0.9563 |

The three clean retrieval rows hold the candidate input constant across channels. Single-channel hybrid ablations use normalized RRF with k=10 and the remaining channel. Disabling a structured component removes its weight from the denominator. The legacy-query and legacy-role contrasts replace one corresponding component of E. The legacy-requirements contrast replaces both skills and experience with D's values, including the legacy taxonomy and evidence interpretation. It measures their combined effect. The role change improved recognition but produced no overall NDCG@5 gain in that contrast. Dropping experience slightly improved NDCG@5.

| Grid ID | Retrieval / skills / experience / role | NDCG@5 | Recall@10 |
|---|---|---|---|
| weights_0 | .50 / .35 / .10 / .05 | 0.8960 | 0.9875 |
| weights_1 | .40 / .40 / .15 / .05 | 0.9128 | 0.9875 |
| weights_2 | .35 / .45 / .15 / .05 | 0.9113 | 0.9875 |
| weights_3 | .45 / .30 / .15 / .10 | 0.9028 | 0.9875 |
| weights_4 | .40 / .35 / .15 / .10 | 0.9134 | 0.9875 |
| weights_5 | .60 / .25 / .10 / .05 | 0.8721 | 0.9875 |

All four extraction/contact guardrails passed and the selected configuration met the Recall@10 tolerance. The protocol takes the first admissible vector within 0.005 of the best. Hence weights_1 was selected although weights_4 had the highest point estimate. In the leave-one-family-out weight check all 16 folds selected weights_1. The authored rules and their shared extraction checks were held fixed. For selected minus D, mean paired NDCG@5 was +0.093452, SD 0.091247, with family bootstrap 95% interval [0.049747, 0.139939] (2,000 resamples, seed 15026). Twelve families improved, two tied, two declined. The uncertainty calculation holds the job pool and selected vector fixed. It does not estimate transport to new employers.

## Extraction and available evidence

| Exact target | Legacy P | Legacy R | Legacy F1 | Enhanced P | Enhanced R | Enhanced F1 |
|---|---|---|---|---|---|---|
| groups | 0.3590 | 0.3500 | 0.3544 | 0.9268 | 0.9500 | 0.9383 |
| skill_detection | 0.9767 | 0.9545 | 0.9655 | 0.9778 | 1.0000 | 0.9888 |
| spans | 0.9767 | 0.9545 | 0.9655 | 0.9778 | 1.0000 | 0.9888 |
| alternatives | 0.2500 | 0.2500 | 0.2500 | 1.0000 | 1.0000 | 1.0000 |
| learning | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| not_required | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| preferred | 1.0000 | 0.1250 | 0.2222 | 1.0000 | 1.0000 | 1.0000 |
| required | 1.0000 | 0.2778 | 0.4348 | 1.0000 | 0.9444 | 0.9714 |
| uncertain | 0.2857 | 0.5000 | 0.3636 | 0.5714 | 1.0000 | 0.7273 |
| unclassified | 0.1667 | 0.8000 | 0.2759 | 1.0000 | 0.8000 | 0.8889 |

Typed groups had TP/FP/FN 14/25/26 for legacy and 38/3/2 for enhanced. Macro F1 across group categories rose from 0.3828 to 0.9313. Canonical skill detection had 42/1/2 and 44/1/0 respectively. False mandatory group count was zero for both. For the uncertain class enhanced precision was only 0.5714. Exact spans use the original text. Alternative groups count as one observation.

| Title or experience measure | Legacy | Enhanced |
|---|---|---|
| accuracy | 0.6154 | 1.0000 |
| macro_f1 | 0.5655 | 1.0000 |
| assigned_precision | 1.0000 | 1.0000 |
| coverage | 0.3462 | 0.7308 |
| incorrect_assignment_rate | 0.0000 | 0.0000 |
| kind_accuracy | 0.3500 | 1.0000 |
| minimum_exact | 0.3500 | 1.0000 |
| range_exact | 0.0000 | 1.0000 |
| numeric_mae | 0.0000 | 0.0000 |

All seven unknown titles were rejected by both profiles. Legacy also abstained on ten known titles. Enhanced assigned 19 correct primary roles. The experience sample contained nine general, three specific, two preferred, two alternative and four unknown cases. Both profiles abstained on the four truly unknown cases. Zero numeric MAE covers only three comparable legacy predictions versus sixteen enhanced ones. Title and experience perfection on these small development examples requires independent replication.

| Top-ten measure, original nominal weights | Legacy | Enhanced E |
|---|---|---|
| assessable | 0.3750 | 0.7688 |
| skills | 0.2437 | 0.7688 |
| experience | 0.1313 | 0.0813 |
| role | 0.7562 | 0.9188 |
| retrieval_only | 0.1313 | 0.0375 |
| available_weight | 0.6362 | 0.8231 |

Across the 160 top-ten positions, legacy available-weight counts were 0.50×21, 0.55×79, 0.60×13, 0.65×8, 0.85×5, 0.90×34. For E they were 0.50×6, 0.55×31, 0.85×7, 0.90×103, 1.00×13. Below-full experience scores occurred in 12 versus 5 positions and zero role scores in 84 versus 101. These are component outcomes and cannot establish legal or hiring eligibility. At the descriptive score cutoff ≥0.9, legacy had twelve jobs (one grade 1, one grade 2, ten grade 3), E nine (all grade 3). Across all top-five positions 47 legacy and 43 E positions had grade below 2. For example, E ranked job `signal` for candidate `ledger` in its top five at 0.7573 despite grade 0 and a zero role component. Available weight and relative scores do not measure qualification probability.

## Identifier perturbation

| Paired development measure | Legacy | Enhanced E |
|---|---|---|
| max_delta | 0.1888 | 0.0000 |
| mean_delta | 0.0163 | 0.0000 |
| overlap5 | 0.9250 | 1.0000 |
| order_changed | 1.0000 | 0.0000 |
| rho | 0.9734 | 1.0000 |
| evidence_changed | 0.0000 | 0.0000 |

Each pair shared professional text, experience, preferences and jobs while changing synthetic labelled name, phone, email and header order together. Every legacy full order changed. All enhanced full orders were identical across the paired variants. This design cannot attribute the original sensitivity to an individual field or establish demographic fairness.

## Historical operational comparison

At 2026-11-27T18:35:15.857275+00:00 the local Jobicy scan found 0 fresh-active listings in the configured pool. Of the latest 100 stored records, 100 met retention and 46 met the Türkiye remote filters for historical comparison. Both versions ranked all 46 for a two-year backend candidate with Python, FastAPI, SQL, PostgreSQL, Git and Docker. No network synchronization took place. The observations lack relevance labels.

| Measure | Legacy top 10 | Selected top 10 | Legacy all 46 | Selected all 46 |
|---|---|---|---|---|
| retrieval_only | 0.8000 | 0.7000 | 0.8261 | 0.6739 |
| assessable | 0.1000 | 0.1000 | 0.1522 | 0.2826 |
| skills | 0.0000 | 0.0000 | 0.1304 | 0.2174 |
| experience | 0.1000 | 0.2000 | 0.0217 | 0.1304 |
| role | 0.1000 | 0.1000 | 0.0217 | 0.0652 |
| available_weight | 0.5150 | 0.4350 | 0.5489 | 0.5098 |

Within the ten returned items, skill availability remained zero in both profiles. Across all 46 listings observed group counts (legacy → selected) were mandatory 4 → 10, preferred 4 → 6, explicitly unnecessary 1 → 1, uncertain 63 → 63, unclassified 242 → 234. In the local anonymized order, J006 moved from second to first, J005 left the top ten and J020 entered it. Seven selected top-ten positions still relied on retrieval alone. Changed coverage or order cannot establish accuracy on this pool.

## CPU cost and artifacts

Python 3.11.9, local E5, CPU with four inference threads, batch size 16, 384-dimensional normalized embeddings. One cold TF-IDF load took 0.1746 s and one E5 initialization 58.3580 s. Building the semantic job index on 20 misses took 1.1302 s, and reading the same 20 cached jobs took 0.0157 s. Peak observed process working set was 829.6 MiB.

| Warm operation | Legacy median ms | SD ms | Enhanced median ms | SD ms |
|---|---|---|---|---|
| query_preparation | 0.0031 | 0.0010 | 0.0380 | 0.0967 |
| skill_extraction | 2.9719 | 0.8699 | 3.2622 | 0.5731 |
| role_recognition | 0.5331 | 0.3175 | 0.2299 | 0.2242 |
| requirement_interpretation | 3.1330 | 1.7225 | 2.2374 | 0.4972 |
| candidate_encoding | 52.5250 | 11.3314 | 44.9262 | 15.8083 |
| rank_complete | 174.8677 | 22.8268 | 163.4067 | 28.8595 |

Each candidate measurement used 16 profiles. Each job-side interpretation used 20 descriptions. Enhanced standalone experience interpretation had median 0.0247 ms. Legacy interprets experience inside the requirements pass. Rank timing starts with prepared in-memory resources and includes explanations. The operational index-and-rank timings were 43.56 and 4.12 s, sequentially sharing the encoder cache. The earlier Task 14 complete-service timings on a different 47-job pool were 14.124 and 5.549 s. The three timing scopes must be interpreted separately.

- `artifacts/model-evaluation/legacy_errors.json` contains the original predictions.
- `artifacts/model-evaluation/development.json` contains all per-candidate orders, metrics, weights, extraction counts, timings, versions and hashes.
- `artifacts/model-evaluation/operational.json` contains retained-pool aggregates and anonymized job order.
- `artifacts/model-evaluation/figures/` contains 12 numbered figures in PNG and SVG, and nine CSV tables including per-candidate, cohort, language, extraction, roles, stability, folds and coverage results.
- `data/processed/{tfidf_evaluation,embedding_evaluation,hybrid_evaluation}/task15_reference.json` and `data/processed/hybrid_evaluation/task15_development.json` hold the separate historical reproductions.
- `configs/quality_freeze.json` records the development selection and its provenance.

## Independent review boundary

No independent ranking or extraction labels were supplied. Inter-annotator agreement was not measured. The owner should have independent reviewers author new families, grade every ranked pair, annotate passages and titles, check cross-language family overlap and adjudicate discrepancies before revealing scores. Bind their review to the frozen manifest and run the holdout command once. The default stays legacy pending independent evidence and project-owner review. See the [protocol](EVALUATION_PROTOCOL.md) and [annotation guide](EVALUATION_ANNOTATION_GUIDE.md).

## Execution checks, 27 November 2026

The frozen manifest SHA-256 is `019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0`. The `verify` command returned the four selected weights and this digest. No holdout evaluation was performed.

The normal suite passed 1,232 tests, including the previous 1,216. A second complete, socket-audited run in UTF-8 mode passed 1,232 with zero attempted external connections. An earlier audit run returned six Streamlit failures after a synthetic pool came back empty. A focused rerun and the subsequent full rerun passed. The initiating cause of the first empty pool was not established. Ruff, package dependency checks and the Git whitespace check passed. Python tokenization found zero comment tokens across 17 changed or new Python files. The actual Chrome workflow completed in English and Turkish at 1440, 768 and 390 pixels. Nine CSVs and twelve figures in both PNG and SVG were read back, and all 22 ranking rows in the CSV matched the development JSON.
