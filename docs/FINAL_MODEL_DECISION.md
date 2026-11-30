# Final model decision

**Retain `legacy` as the production default for CareerMatch-AI.** The recommendation service and bilingual Streamlit interface use the existing explainable hybrid. Preserve `experimental-1.1.0` and `experimental-1.2.0` for explicitly selected research runs. TF-IDF and local multilingual E5 remain comparison methods and the two retrieval channels.

Weighted reciprocal rank fusion (RRF) achieved the highest observed NDCG@5 under both frozen exploratory references. Legacy ranked third overall and first among the hybrids. Keeping legacy is a conservative deployment decision. The evaluation measured retrieval order, structured evidence and interpretation errors. It provides no direct evidence of better hiring outcomes or of the user experience of a new RRF-plus-explanation architecture.

| Consideration | Evidence for the decision |
|---|---|
| Quality near the top | Primary NDCG@5 was 0.825296 for RRF, 0.799853 for legacy and 0.769575 for the stronger exploratory hybrid, 1.2.0. |
| Depth versus first result | Both experimental profiles recovered all binary-relevant jobs within ten positions on primary labels. Legacy placed a relevant job first for nine families, versus eight for each experimental profile. |
| Explanations | Revised requirement-group F1 reached 0.2326. Experimental title recognition improved, but 1.2.0 experience-kind accuracy fell to 0.36 from 0.52 in 1.1.0. |
| Transfer and uncertainty | The experiments favored both research profiles over legacy on development NDCG@5. The ordering reversed on previously unscored families. All three primary paired hybrid intervals included zero. |

Legacy weights for retrieval, skills, experience and role are 0.50, 0.35, 0.10 and 0.05. Both experimental profiles retain 0.40, 0.40, 0.15 and 0.05. Weighted RRF uses lexical and semantic weights of 0.40 and 0.60 with k = 10. The decision uses the prespecified metric and the frozen configurations. No new selection threshold was introduced.

Twelve synthetic families shared twenty jobs, with AI-assisted labels and zero completed human reviews. The strongest observed retrieval result warrants further study on an untouched dataset. A production architecture change would require separate evaluation of explanation quality, runtime and user outcomes. [Academic evaluation, research questions and limitations](ACADEMIC_EVALUATION_SUMMARY.md)
