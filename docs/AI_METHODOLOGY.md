# AI matching methodology

The application ranks a common, permission-checked job pool for one candidate. Retrieval measures text similarity. Structured matching measures evidence for skills, roles and experience. The final score orders the current pool.

## Lexical retrieval

The approved training set contains 24 synthetic documents. The custom tokenizer normalizes Unicode to NFC, removes control characters and recognized contact patterns, case-folds text and retains technical tokens such as C++ and C#. Word unigrams and adjacent bigrams form a 298-term training-only vocabulary. For count c > 0 the vectorizer uses sublinear TF = 1 + ln(c). A missing term has weight zero. With N training documents and document frequency df, smoothed IDF = ln((1 + N)/(1 + df)) + 1. Each document's TF × IDF vector is L2-normalized. Sparse dot products between unit vectors give cosine similarity. Unseen vocabulary contributes zero.

Model initialization loads the approved artifact or fits only the approved training corpus and verifies the resulting identity. Candidates and jobs are transformed with that fixed representation. A different corpus, vocabulary, IDF, configuration or numerical dependency fingerprint can invalidate the artifact. The approved model ID is `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`. [Lexical implementation](../src/careermatch/matching/tfidf_baseline.py) · [Training fixture](../tests/fixtures/tfidf/training.json)

## Semantic retrieval

CareerMatch uses the pretrained multilingual `intfloat/multilingual-e5-small` encoder at revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Acquisition is explicit. The loader verifies the local manifest, expected files, sizes, hashes and architecture, uses safetensors and disables remote model code. The project uses frozen inference weights.

Candidate text receives the `query: ` prefix. Job title and description receive `passage: `. The fast tokenizer supplies offsets for chunks with a default 384-token content budget and 32-token overlap. The chunker prefers nearby sentence or line boundaries, then checks the prefixed token count against the 512-token model limit. Within a chunk, mean pooling sums token representations weighted by the attention mask and divides by the unpadded token count. The encoder L2-normalizes chunk vectors, averages them and normalizes the document vector again. Its output is a finite 384-dimensional float32 vector. The index compares unit vectors by cosine. The UI can report raw cosine and (1 + cosine)/2. Fusion uses ranks from the raw similarities.

Verified local CPU inference produced results in English and Turkish. Only job vectors can persist in SQLite. Reuse requires the permitted job, matching passage and compatible encoder identity. A new candidate is encoded for the new request. [Semantic implementation](../src/careermatch/matching/embeddings/encoder.py) · [CPU comparison](FINAL_DEPENDENCY_SECURITY.md)

## Weighted reciprocal rank fusion

For each channel, sort scores descending and assign exact ties their average one-based rank. Both channels must cover the same unique job identities. A constant channel is uninformative. A zero lexical candidate vector also disables the lexical channel. Redistribute the 0.40 lexical and 0.60 semantic weights over informative channels.

For job j, with effective channel weights a and b, lexical rank rL and semantic rank rS, the retrieval component is:

```text
R(j) = min(1, 11 × (I[lexical cosine > 0] × a/(10+rL) + b/(10+rS)))
```

A zero lexical overlap contributes zero even when the lexical channel distinguishes other jobs. If both channels are uninformative, R is unavailable. The constant 11 normalizes the case of two first-place ranks to one. Tiny floating-point differences can break a near tie before exact-tie handling applies. [Fusion implementation](../src/careermatch/matching/hybrid/fusion.py)

## Structured evidence and final score

The candidate can accept a detected skill, explicitly confirm a skill or exclude one. Required and preferred units are scored independently. In the legacy profile, accepted and confirmed support receive 1.00 and positive detected support receives 0.75. Learning, ambiguous and excluded skills provide no positive credit. An alternative group such as “SQL or PostgreSQL” contributes once, taking its strongest supported alternative. Average credits within each available category, then combine required/preferred averages with configured weights 0.80/0.20, renormalizing over available categories. An explicit unsupported requirement can score zero. A posting without assessable requirements leaves the component unavailable.

For a general minimum experience requirement with known candidate years, meeting it scores one. Below the minimum the score is candidate years divided by required years. Unknown years and skill-specific requirements leave general experience unavailable. An exact selected role scores one, a related role 0.5, a known different role zero. Missing role evidence leaves that component unavailable. The research profiles introduce versioned interpretation changes and use a different weight vector.

| Component | Legacy | Experimental 1.1.0 / 1.2.0 |
|---|---:|---:|
| RRF retrieval | 0.50 | 0.40 |
| Skills | 0.35 | 0.40 |
| Experience | 0.10 | 0.15 |
| Role | 0.05 | 0.05 |

Let A contain the available components. Coverage is the sum of their configured weights. For positive coverage, each effective weight equals its configured weight divided by coverage. The final score is the weighted sum of available component values. Zero coverage yields no score. Final ordering puts available scores first, sorts descending and uses stable job identity for equal scores. The card exposes the evidence basis and coverage so a strong retrieval-only result can be interpreted correctly.

**Worked example.** A fictional job has retrieval 0.90, skill match 0.80, unknown experience and exact role match 1.00. Coverage is 0.90. The legacy score is (0.50 × 0.90 + 0.35 × 0.80 + 0.05 × 1.00) / 0.90 = **0.866667**. The production scoring function returned 0.8666666666666667 and coverage 0.90 for these inputs. This is a relative matching score. A hiring probability would require separate outcomes and calibration. [Scoring implementation](../src/careermatch/matching/hybrid/scoring.py)

Weighted RRF had the highest exploratory NDCG@5, while legacy led the three explainable hybrids. The experimental profiles' advantage on development data did not transfer. The application therefore retains legacy with its explicit evidence components. [Academic results](ACADEMIC_EVALUATION_SUMMARY.md) · [Model decision](FINAL_MODEL_DECISION.md)

## Güncel Legacy ilan kanıtı

17-F, başlık ve madde sınırlarını yerel koşullarla birleştirir. Aday gereksinimi, tercih, şirket teknolojisi ve belirsiz ifadeler ayrı yorumlanır. Genel sayısal deneyim, tercih edilen deneyim ve teknolojiye özgü süre farklı kanıt olarak taşınır. Tarihsel metrikler özgün kaynak sürümlerine aittir. [İki dilli sentetik karşılaştırma](REAL_WORLD_REQUIREMENT_EXTRACTION_VALIDATION.md)

## Kanıt sınıflandırması ve sıralama politikası

Görev 17-G, düşük kapsamlı ilanlarda metin getirim ağırlığının yükselmesi etkisini ölçmek için `QualificationEvidence` taksonomisini ve üç deneysel sıralama politikasını (`evidence_aware`, `coverage_adjusted`, `evidence_grouped`) değerlendirdi. Sabit yerel E5 sentetik karşılaştırmasında en yüksek NDCG@5 ve NDCG@10 değerlerini `legacy` koruduğu için üretim varsayılanı `legacy` olarak bırakıldı. [Sentetik sıralama karşılaştırması](REAL_WORLD_EVIDENCE_AWARE_RANKING_VALIDATION.md)
