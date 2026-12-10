# Academic evaluation summary

CareerMatch-AI asked whether skill-aware hybrid scoring improves CV-to-job ranking over lexical or semantic similarity and whether the system gives understandable results on newly retrieved jobs. The ranking answer depends on the population and the depth of the list. The service demonstrated that it can expose evidence for provider listings. User comprehension and recruitment effectiveness remain open questions. [Final production decision](FINAL_MODEL_DECISION.md)

## Reading the measures

Precision@K divides the number of binary-relevant jobs in the first K by K. Recall@K divides that count by all binary-relevant jobs for the family. Reciprocal rank is the inverse position of the first binary-relevant job, or zero when absent. MRR averages it over families. NDCG@K discounts graded gain with rank and divides by the ideal discounted gain for the same judgments. Sparse relevance limits even perfect-order precision. Directional results filter the same rankings by candidate and job language.

For extraction, precision is the fraction of predicted groups that match the reference, recall is the fraction of reference groups found, and F1 is their harmonic mean. The unit is an exact requirement group. Role accuracy compares the predicted primary role with the reference title label. Experience measures distinguish interpretation kind from numerical evidence. Paired bootstrap intervals resample candidate families with the same draws for both methods. Their scope is sampling variation within this small synthetic population. The sensitivity comparison changes reference labels while keeping the predictions fixed.

## Historical baselines

Tasks 07 and 08 used 24 TF-IDF training documents and ten shared synthetic evaluation cases. Some pools contained three or fewer jobs. Under the historical positive-grade convention, TF-IDF and E5 each returned P@3 of 0.533333 and R@3 of 0.900000. E5 improved MRR from 0.733333 to 0.850000 and NDCG@3 from 0.777522 to 0.863093. The historical hybrid scored 0.850000 and 0.861377 on the same two measures. [Shared baseline experiment](MODEL_COMPARISON.md)

Task 09 also used an expanded development population of 24 candidates and 240 pairs. Legacy reached P@3 0.458333, R@3 0.791667, MRR 0.885417 and NDCG@5 0.859382. The original neutral missing-evidence ablation produced P@3 0.472222 and R@3 0.812500. Its treatment of missing components belongs to that specific experiment. [Hybrid experiments](HYBRID_EVALUATION.md)

## Development, audit and model selection

Task 15 development comprised 16 synthetic candidate families, 20 job families and 320 explicit judgments, with 41 binary-relevant pairs. Extraction used 32 passages, 26 titles and 20 experience examples. Task 15 treats grades 2 and 3 as binary-relevant. NDCG gives positive gain to grade 1 as well. Candidate-family macro NDCG@5 was the prespecified primary endpoint.

Task 15-B reproduced the development results and identified gaps in review validation, evidence availability and requirement interpretation. B.1 preserved the historical source archive, tightened input and exclusive publication checks, and introduced versioned context, alias and experience-scope corrections. The selected weights were inherited. On the 40 development requirement groups, exact-group F1 reached 0.3544, 0.9383 and 1.0000 for legacy, 1.1.0 and 1.2.0 respectively. The two research profiles also reached 1.0000 on development primary-role and experience-kind accuracy. [Operational audit](TASK_15B_OPERATIONAL_AUDIT.md) · [Corrective study](TASK_15B1_CORRECTIVE_HARDENING.md)

On development data the enhanced ranker with original weights achieved NDCG@5 of 0.8960. Removing skills, role or experience individually gave 0.8005, 0.8875 and 0.9018 respectively. Removal of the lexical or semantic channel yielded 0.8420 or 0.8759. Restoring legacy requirement interpretation yielded 0.8181 and changed both skill and experience evidence. Six weight vectors were considered on development only. The first admissible vector within 0.005 of the highest development score was selected in all 16 leave-one-family-out checks. Its paired gain over legacy was 0.093452 [0.049747, 0.139939]. [Weight search and ablations](FINAL_MODEL_EVALUATION.md)

For paired synthetic contact headers with identical professional content, all 16 legacy orders changed. Its mean top-five overlap was 0.925 and its maximum score change was 0.1888. All enhanced orders remained identical, with zero score change. This experiment tests the combined perturbation of labelled names, telephone numbers, email addresses and header order. Demographic fairness requires separate evidence. [Identifier perturbation](FINAL_MODEL_EVALUATION.md#identifier-perturbation)

## Frozen exploratory ranking

Each of the six methods ranked all 20 jobs for each of the 12 families once. Primary labels came from the second AI review. The original first-pass labels supplied the sensitivity analysis on the same predictions. Scores below were read from the verified result and rounded only for display.

| Method | Development NDCG@5 | Primary NDCG@5 | Sensitivity NDCG@5 | Primary P@5 | Primary R@10 | Sensitivity R@10 |
|---|---:|---:|---:|---:|---:|---:|
| TF-IDF | 0.7670 | 0.738797 | 0.762781 | 0.2500 | 0.9028 | 0.8833 |
| Multilingual E5 | 0.7320 | 0.818807 | 0.824830 | 0.2667 | 0.9722 | 0.9458 |
| Weighted RRF | 0.7535 | **0.825296** | **0.835880** | 0.2667 | 0.9444 | 0.9181 |
| Legacy | 0.819350 | 0.799853 | 0.811032 | 0.2667 | 0.9722 | 0.9042 |
| Experimental 1.1.0 | 0.912802 | 0.751052 | 0.757658 | 0.2833 | 1.0000 | 0.9208 |
| Experimental 1.2.0 | 0.912802 | 0.769575 | 0.778712 | 0.2833 | 1.0000 | 0.9208 |

RRF led both exploratory references. The earlier closeout described the full order as stable. The saved scores show that the first four positions held and TF-IDF and 1.1.0 exchanged fifth and sixth place. All three hybrids retained their relative order. Both experimental profiles recovered every primary binary-relevant job in the first ten, while losing their development advantage over legacy at NDCG@5. Primary and sensitivity labels contained 21 and 25 binary-relevant pairs out of 240. Four grades crossed the binary threshold. With five places in the precision denominator, their family-macro P@5 ceilings were 0.350000 and 0.416667. Relevance density limits raw precision comparisons with development.

| Direction | Relevant pairs, primary / sensitivity | Zero-relevant families | TF-IDF | E5 | RRF | Legacy | 1.1.0 | 1.2.0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EN → EN | 7 / 9 | 0 | .8797 / .8690 | .9582 / .9277 | .9593 / .9362 | .9053 / .8853 | .8187 / .7978 | .8302 / .8079 |
| EN → TR | 2 / 3 | 4 | .8565 / .7407 | .8827 / .7564 | .9004 / .7694 | .9004 / .7694 | .8319 / .8124 | .9158 / .8629 |
| TR → EN | 4 / 5 | 2 | .9003 / .9060 | .8679 / .9016 | .8901 / .9346 | .8592 / .9418 | .7943 / .8379 | .7903 / .8340 |
| TR → TR | 8 / 8 | 1 | .8513 / .8870 | .8832 / .9055 | .8909 / .9146 | .8909 / .9146 | .8741 / .9085 | .8800 / .9234 |

Method cells show primary / sensitivity NDCG@5. Each direction filters the full orders to ten jobs and keeps all six source-language families. Under primary labels 1.2.0 led EN → TR and placed last on TR → EN. Four of six EN → TR families had no binary-relevant job. Directional differences have limited statistical precision.

| Paired NDCG@5 difference | Primary mean [95% interval] | Sensitivity mean [95% interval] |
|---|---|---|
| 1.1.0 minus legacy | −0.048801 [−0.120883, 0.005322] | −0.053374 [−0.117420, −0.005739] |
| 1.2.0 minus legacy | −0.030278 [−0.082176, 0.011795] | −0.032319 [−0.078577, 0.004767] |
| 1.2.0 minus 1.1.0 | 0.018523 [0.000000, 0.041514] | 0.021055 [0.003717, 0.042109] |

These are absolute differences. The percentile bootstrap used 2,000 paired family draws with seed 15026. All three primary intervals included zero. The intervals condition on the fixed jobs and AI-assisted judgments and cannot establish population-level superiority.

## Structured evidence and error analysis

| Exploratory measure | Legacy | 1.1.0 | 1.2.0 |
|---|---:|---:|---:|
| Exact groups TP / FP / FN | 13 / 50 / 50 | 14 / 50 / 49 | 15 / 51 / 48 |
| Micro precision / recall / F1 | .2063 / .2063 / .2063 | .2188 / .2222 / .2205 | .2273 / .2381 / .2326 |
| False mandatory groups / non-required gold groups | 2/33 | 2/33 | 2/33 |
| Correct alternatives | 2/6 | 2/6 | 2/6 |
| Correct roles, full / overlap-excluded | 10/30 · 9/29 | 13/30 · 12/29 | 13/30 · 12/29 |
| Correct experience kinds / correct minima, each out of 25 | 4 / 4 | 13 / 10 | 9 / 10 |
| Exact boundary pairs | 0/6 | 1/6 | 1/6 |
| Minimum-year MAE | Undefined, n=0 | 0.5 years, n=9 | 0.5 years, n=9 |
| Top-ten retrieval-only / assessable evidence | .9333 / .0667 | .7000 / .3000 | .7333 / .2667 |
| Mean available component weight | .5233 | .5054 | .5079 |
| Available skill / experience / role components | .0667 / 0 / 0 | .2167 / .1167 / .0250 | .2667 / 0 / .0250 |

Explicit mandatory skills were often left unclassified. Two explicitly unnecessary groups were predicted as mandatory. None of the profiles exactly recognized any of the five learning groups or seven unnecessary groups. Some alternatives were split, others retained the skill set but lost the required category. The development audit also found an ordinary verb interpreted as a technical skill. Narrow context rules helped curated cases but transferred unevenly to new expressions. The results cannot apportion error among rule design, wording ambiguity and label uncertainty.

All three profiles correctly abstained on eight unknown roles. Modified titles for known roles were often missed. Each experimental profile recovered three more correct roles than legacy. Removing the repeated title preserved that comparison. The revised profile reclassified four general experience requirements as technology-specific while preserving their numerical minima. Both experiments recognized both alternative paths and all four unknown experience statements.

Strong textual retrieval placed a weakly relevant job first with every structured component missing. Elsewhere, assessing a preferred skill yielded a zero score and a lower rank than when that component was unavailable. Newly assessed required skills helped demote an irrelevant job. Other components sometimes changed simultaneously. Family-level primary NDCG@5 changes for 1.2.0 versus legacy ranged from −0.2647 to +0.1155. Coverage measures whether evidence is present. Extraction agreement and ranking relevance must be measured separately. A relative ranking score gives no probability of qualification or hiring.

## Historical provider observations and runtime

The Jobicy audit examined 100 stored listings, with 46 meeting the historical Türkiye/remote filters and zero freshly confirmed active at the audit time. Across those 46, 1.1.0 produced 16 required or preferred groups and 1.2.0 produced 82. For one synthetic candidate, top-ten assessable evidence rose from 0.10 to 0.80. The sample had no relevance judgments or human comprehension scores. On the exploratory population top-ten assessable evidence instead fell from 0.3000 to 0.2667 between these profiles. [Historical provider comparison](TASK_15B1_CORRECTIVE_HARDENING.md)

A Task 15 development cold start took 58.36 s for E5 and 0.175 s for TF-IDF. Warm complete ranking medians were 174.9 ms for legacy and 163.4 ms for the original-weight enhanced ranker. A separate Task 12 test prepared 20 stored job vectors in 10.944 s cold and 0.056 s after reopening the cache, with twenty hits and zero job-encoding calls. Candidate encoding and model startup are separate costs. The single exploratory CPU run took 77.358 s including checks and publication, with 42.359 s in prediction and 4.27 GiB peak committed memory for the monitored process group. Method-specific exploratory timings remain unmeasured. [Development runtime](FINAL_MODEL_EVALUATION.md#cpu-cost-and-artifacts) · [Persistent cache experiment](EMBEDDING_CACHE.md)

## Answers to the original research questions

| Question | Evidence and assessment |
|---|---|
| RQ1. Does multilingual semantic retrieval improve ranking over TF-IDF? | Partially supported. E5 improved historical NDCG@3 and exploratory NDCG@5, while trailing TF-IDF on development NDCG@5. |
| RQ2. Does weighted fusion improve on individual retrieval methods? | Partially supported across studies. RRF led both channels under both exploratory references. On development it exceeded E5 and trailed TF-IDF. |
| RQ3. Does structured hybrid matching improve on retrieval-only ranking? | Supported in development. The expected improvement over the strongest retrieval method was contradicted on exploratory NDCG@5. Primary R@10 favored the experiments. |
| RQ4. Does enhanced requirement interpretation improve precision, recall and F1? | Supported directionally in both studies. Even the strongest exploratory profile recovered only 15 of 63 exact groups. |
| RQ5. Does expanded role recognition improve interpretation while limiting incorrect assignments? | Supported on the measured titles. Both experiments recognized three additional exploratory titles while continuing to abstain on every unknown title. |
| RQ6. Does enhanced matching reduce retrieval-only recommendations while maintaining or improving relevance? | Partially supported. Retrieval-only results decreased, but exploratory NDCG@5 also fell versus legacy. |
| RQ7. How sensitive are recommendations to irrelevant identifiers? | The controlled development perturbation supports greater stability for the enhanced profile. Sensitivity to other identifiers remains inconclusive. |
| RQ8. How well do the models perform across the four English/Turkish directions? | Directional variation is supported. A general bilingual advantage remains inconclusive given sparse cross-language relevance and shared jobs. |
| RQ9. How do individual components contribute? | Partially supported by development ablations. Skill removal caused the largest decrease among the three structured components removed individually. Removing experience slightly raised NDCG@5. Transfer of isolated effects to the exploratory population is untested. |
| RQ10. What are the performance and resource costs? | Measured for local CPU startup, warm ranking, vector reuse and the complete exploratory run. Production capacity and per-method exploratory cost remain inconclusive. |

## Contributions, limitations and future work

CareerMatch-AI integrates bilingual PDF/DOCX resume processing, context-aware technical skill extraction, TF-IDF, multilingual E5, weighted RRF and explainable hybrid ranking. Local geographic eligibility checks and permission-aware Jobicy integration feed SQLite job storage and a persistent cache of approved job embeddings. The end-to-end recommendation service and bilingual Streamlit interface expose source freshness, evidence and missing components. Versioned implementations, fully judged common pools, separation of predictions from references and reproducible reductions make controlled comparison possible.

This was an AI-assisted, prediction-blind synthetic exploratory evaluation. Separate AI conversations produced the source examples and first annotations. The second AI review saw previous labels and development findings. Twelve candidate families and twenty job families supplied 240 judgments per reference variant. The 95 extraction examples comprised 40 passages, 30 titles and 25 experience statements. AI review covered 335/335 items, completed human review covered 0/335, independence is false and inter-annotator agreement is unmeasured. Both variants share jobs, predictions and extraction references. A known title repetition, remaining conceptual overlap, uneven language-specific relevance and the small family count constrain inference. There is no independent real-world recruitment validation or defensible single overall accuracy percentage.

Future work should begin with a broader independently reviewed bilingual dataset and direct real-world validation. Research priorities include semantic requirement classification, negation and learning context, role-title recognition, experience scope and ranges, and evidence-aware ranking calibration. A separate study could evaluate RRF followed by a structured explanation layer and additional permission-approved job sources. Optimization informed by the present errors requires a new untouched evaluation dataset. [Frozen protocol and verification](EXPLORATORY_EVALUATION_RUNNER.md)

The raw exploratory result SHA-256 is `f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f`. Both frozen model manifests and the bound dataset verify against that study's recorded provenance.
