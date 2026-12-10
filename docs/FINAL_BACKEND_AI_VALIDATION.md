# Backend and AI validation

Task 16-C, 1 December 2026. **H01 (P1) and H03 (P2) are closed in the production checkout.** The historical environment remains at the preserved revision. See the [executed checks](FINAL_BACKEND_TEST_RESULTS.md) and the [historical reproduction procedure](HISTORICAL_REPRODUCIBILITY.md).

## Named profiles

The service previously selected the enhanced interpreter for 1.1.0 but applied the research weights only to 1.2.0. The integration test passed the selected weights explicitly to 1.1.0. Removing that argument exposed legacy weights in an actual recommendation. Both frozen manifests specify the same selected experimental weights.

| Public profile | Ranker | Previous default | Verified default |
|---|---|---|---|
| Omitted or `legacy` | HybridRanker | .50/.35/.10/.05 | .50/.35/.10/.05 |
| `experimental-1.1.0` | EnhancedRanker | .50/.35/.10/.05 | .40/.40/.15/.05 |
| `experimental-1.2.0` | RevisedRanker | .40/.40/.15/.05 | .40/.40/.15/.05 |

Order is retrieval, skills, experience, role. ModelResources resolves the selected vector once per instance. It validates any explicit vector and rejects unknown profiles and incompatible legacy overrides. RecommendationService uses the resource profile for its planner and ranker. The public `model_ids.matching_profile` identifies the implementation family. The additive `model_ids.weights_source` records `named_default` for omission, `explicit_selected` for an explicitly supplied equal vector, or `custom` for a different valid experimental vector. Each item carries the actual vector in `quality.configured_weights` and the scoring weights in `quality.effective_weights`. A run identifier for a custom research procedure should include the actual vector.

## Approved lexical initialization

On an artifact miss the previous service requested the evaluation loader, which opened training and labelled test files and validated their separation before returning the training documents. Removing access to the test file prevented a real recommendation. The previous fallback also published its calculated model ID without checking it against the approved ID.

The service first checks the approved artifact location. An existing entry takes the validated JSON loader path. Only a missing entry permits an in-memory training fit. The bounded training reader opens the existing 24-document training file, verifies its historical digest with CRLF normalized to LF, and validates the training contract. It reads no labelled input. Both paths verify the normalized corpus and complete model identity before publishing the resource under its initialization lock. The service does not write the fitted model. The separate evaluation loader continues its original training/test split, judgment-key and contamination checks.

| Identity | Verified SHA-256 |
|---|---|
| Training JSON, LF-normalized | `8445a4d943f6c5587393665e4e3aa8f15f7457ef1fec88fca1671402f7b6846e` |
| Normalized training corpus | `a75a89cfed068e307cac311b733351faae07ad7ce559e2b9466286b14c463c4a` |
| Approved serialized artifact, raw | `5925f3e3a25bf689c7915565212fb34a472ea2b52986030b31b0222191566079` |
| Approved model state | `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821` |

The installed artifact and an in-memory fit exported equal states with 298 vocabulary terms. State hashing includes preprocessing, configuration, limits, vocabulary order, IDF, corpus metadata and the NumPy, SciPy and scikit-learn versions. Changing only the reported dependency versions during a real fit caused rejection. The approved runtime here used NumPy 2.4.6, SciPy 1.17.1 and scikit-learn 1.9.1. The broader installation ranges alone do not certify a model state. No alternate production ID was approved.

Initialization failure returns `model_unavailable`. Warnings distinguish `INVALID_TRAINING_CORPUS`, `INVALID_TFIDF_ARTIFACT`, and `INCOMPATIBLE_TFIDF_ARTIFACT` for incompatible state/runtime. A present unreadable artifact fails closed. A failed initialization can retry after the input is restored. English and Turkish service tests compare entire recommendation items from loaded and fitted states using identical candidate experience and options.

## Pipeline and service evidence

| Boundary | Observed behavior |
|---|---|
| Candidate, planning and eligibility | Synthetic PDF/DOCX inputs reach skill extraction, explicit skill decisions, role selection and local query planning. A missing role requests selection. Geography and freshness checks exclude unverifiable, revoked and expired observations according to policy. Mocked refresh failures preserve only still-verified jobs. |
| Lexical, semantic and RRF | The existing tokenization, word 1–2 grams, IDF and cosine paths run against the approved corpus. Unit tests exercise zero overlap, ties, uninformative channels, duplicate identities, empty pools and deterministic ordering. Weighted RRF retains lexical .40, semantic .60 and k=10. |
| Requirements and scoring | Structured tests cover excluded and negated skills, alternatives counted once, partial support, unknown and zero years, unavailable components and effective weight coverage. A high retrieval-only score retains its evidence limitation. Returned values are relative ranking scores. No hiring probabilities or changes to the research conclusions follow from these tests. |
| Service and storage | Local requests make no refresh attempts. Mocked live-if-due requests cover complete, partial, deferred and failed discovery. Empty storage, missing schema, filter exclusions and unknown geography yield distinct results. Five final-snapshot races cover closure, expiry, revocation, edits and deletion. All discard the obsolete items. |
| Failure isolation | An absent local E5 directory returned `model_unavailable`. Real SQLite query-only connections during cache writes returned `storage_unavailable`. Injecting an invalid-vector ranking error for a second candidate returned `ranking_failed`, its safe warning and no previous candidate items. Subsequent normal requests succeeded. |
| Concurrency and cache | Same-profile candidates and concurrent services using different profiles and languages returned the expected job identities and request-local counters. Per-language rankers share compatible encoders. Reset constructs a new ranker. Durable job vectors survive reset. Unchanged text hits the cache, a changed passage or encoder identity triggers recomputation. Session, storage and serialization checks retain the 16-B candidate privacy boundaries. |

## Local E5 engineering smoke

CPU inference used `intfloat/multilingual-e5-small` at revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Returned semantic identity was `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953`. A temporary demo database contained three active synthetic postings at a fixed clock. An English telescope-scheduling PDF and a Turkish greenhouse-reporting DOCX each passed through CandidateService. Every profile/language combination performed a local request and an identical repeat.

| Profile | EN first hits/misses | TR first hits/misses | Repeat hits/misses per language |
|---|---|---|---|
| legacy | 0/3 | 3/0 | 3/0 |
| experimental-1.1.0 | 3/0 | 3/0 | 3/0 |
| experimental-1.2.0 | 3/0 | 3/0 | 3/0 |

All 12 calls succeeded. Each pair returned identical recommendation items on repeat, three distinct job IDs, finite relative scores and the expected ranker, weights and model provenance. The shared job pool and compatible encoder explain the cross-profile hits. A process-local Python audit hook observed zero external socket attempts. These six engineering cases provide integration evidence only.

## Remaining boundaries

H04 remains open for native PDF resource limits. B11 and B12 remain assigned to 16-F. A different machine or dependency set still needs its own compatibility and deployment verification. CPU smoke on three jobs does not characterize throughput. The historical backup shares a physical volume with the active checkout. Browser reliability, deployment capacity and final release acceptance remain in their respective phases.
