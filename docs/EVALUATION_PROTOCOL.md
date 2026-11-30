# Task 15 development protocol v1

Reference revision `a3e87448910efcf03634c87afa06c244710b0b10` (Task 14 merge). The existing Task 07–09 commands and fixtures at that revision are the legacy reference. Production uses TF-IDF fitted on the approved training fixture, multilingual-e5-small revision 614241f622f53c4eeff9890bdc4f31cfecc418b3, lexical/semantic RRF 0.40/0.60, k=10 and hybrid weights 0.50/0.35/0.10/0.05. Both catalogs start at 1.0.0. Preserve the original interpreter, candidate preprocessing and model fingerprints. Reproduction writes to fresh filenames under the existing historical output roots.

## Questions and hypotheses fixed before development scoring

RQ1–3 compare lexical and semantic retrieval, their weighted fusion and structured reranking on identical fully judged, remote-eligible pools. Semantic retrieval may benefit cross-language matching. Explicit constraints may separate textually similar hard negatives. RQ4–6 ask whether bilingual context rules improve exact requirement/group F1, title recognition, and supported evidence coverage without adding false mandatory skills. RQ7 measures paired identifier perturbations, RQ8 separates the four candidate/job language directions, RQ9 disables one component at a time, and RQ10 measures cold initialization and warm execution separately.

## Model selection

The six weight vectors and tolerances are in `configs/quality_protocol.json`. Select on development only. Maximize mean family NDCG@5. Within 0.005 of the best admissible configuration prefer the original weights, then protocol order. Require Recall@10 within 0.05 of legacy, required-skill and assigned-role precision within 0.05 of legacy and false-mandatory rate increase at most 0.02. Require enhanced identifier perturbation no worse than legacy, unchanged eligibility policy and job-side encoder input. If guardrails fail or NDCG gain over legacy is at most 0.005, recommend legacy. No automatic promotion. Inspect warm cost and memory feasibility separately. Treat selection and its estimated effect on the same development families as exploratory. No null-hypothesis significance claims. Report paired family bootstrap percentile intervals, 2,000 draws using seed 15026. No candidate–job-pair pseudoreplication.

## Population and scoring

New fixtures are AI-authored synthetic development scenarios. All candidate/job pairs within each stated pool receive a human-readable ordinal judgment before scoring. Binary relevance is grade ≥2. Precision divides by K including short pools, recall divides by all binary-relevant jobs, MRR uses the full ranked pool, NDCG uses gain 2^grade−1. No relevant jobs gives zero recall and reciprocal rank, zero ideal DCG gives zero NDCG. Reject incomplete, duplicate and mismatched IDs. Sort ties by canonical job identity ascending. Language analyses recompute metrics within each language subset, using its own ideal ranking. Report macro means and paired differences across candidate families. The historical metrics use their original conventions.

## Independence

Training, prior inspected evaluations, new development, private independent holdout and operational observations have distinct purposes. The developer can inspect development labels only. Holdout authoring is a separate owner/reviewer activity after freezing. Keep translation, paraphrase and contact-field variants together under a declared family. Reject overlapping IDs, families, normalized text hashes and near-duplicate text across splits. Manual bilingual review is necessary for semantic translations. Keep private review material outside Git. Evaluate the frozen manifest once, then archive outcomes. Any subsequent adjustment requires fresh test data. No independent annotations or agreement measurements are assumed. The overlap check uses Unicode-normalized text, labelled contact removal, family IDs and a SequenceMatcher ratio of at least 0.85. Reviewers must also examine translations and paraphrases. The 16 development ranking families share a fixed pool of 20 jobs. A leave-one-family-out sensitivity check repeats weight selection on the remaining development families. Its shared extraction and stability checks are descriptive.

## Task 15-B.1 fixed comparison

The 1.1.0 freeze is retained with a local verified source archive. Compare the two experimental versions at the inherited 0.40/0.40/0.15/0.05 vector. Require the original precision, stability, recall and gain safeguards, and retain 1.1.0 if revised NDCG@5 falls more than the protocol tie margin below 1.1.0. Operational ordering and diagnostic counts do not select weights. Independent inputs require a versioned infrastructure manifest, byte-exact input digests, successful preflight and create-once publication. The commands below describe the original archived source. The current commands are in [the reviewer handoff](HOLDOUT_REVIEWER_HANDOFF.md).

## Offline reproduction

Run from the repository root with the project Python environment active, the approved pinned E5 files locally available, and the evaluation extra installed. The reference scripts accept fresh output filenames. Model evaluation runs CPU inference with local files only.

```powershell
python scripts/evaluate_tfidf.py --output data/processed/tfidf_evaluation/task15_reference.json
python scripts/evaluate_embeddings.py --output data/processed/embedding_evaluation/task15_reference.json
python scripts/evaluate_hybrid.py --output data/processed/hybrid_evaluation/task15_reference.json
python scripts/evaluate_hybrid_ablation.py --suite development --output data/processed/hybrid_evaluation/task15_development.json
python scripts/evaluate_model_quality.py prepare
python scripts/evaluate_model_quality.py validate
python scripts/evaluate_model_quality.py reference
python scripts/evaluate_model_quality.py development
python scripts/evaluate_model_quality.py operational
python scripts/evaluate_model_quality.py report
python scripts/evaluate_model_quality.py verify
```

The single development pass produces ranking, extraction, all four language directions, identifier stability, ablations, weight selection, timing and paired uncertainty. The report command reads that JSON. On the initial study run, use `freeze` after development and before `verify`. Subsequent reproductions verify the existing manifest. It binds normalized source and fixture hashes and runtime versions. Elapsed time and memory may vary. The optional operational command uses the authorized local database and performs zero synchronizations.

The archived command above applies to the original source only. On the corrected release, after independent annotation and adjudication, verify `configs/quality_freeze_15b1.json` and run `python scripts/evaluate_model_quality.py validate-holdout --directory PATH --manifest configs/quality_freeze_15b1.json`. Following successful preflight, the future scoring command uses `holdout` with those same arguments. Copy the three blank files from `docs/holdout-template` to a private directory. Record the verified manifest digest, review procedure and status. The holdout runner loads the approved lexical artifact, verifies the pinned model, and evaluates one fixed selection without applying the development grid. It uses a distinct create-once output at `artifacts/model-evaluation/holdout.json`.
