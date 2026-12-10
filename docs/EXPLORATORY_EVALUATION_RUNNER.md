# Frozen exploratory evaluation runner

This runner measures six fixed methods on the same synthetic inputs with two sets of relevance judgments. The unit of comparison is the candidate family. Task 15-C.6 prepares and tests the infrastructure. The project owner authorizes the first scoring run separately in Task 15-C.7.

## Reproduce the environment

Use the repository root on the evaluation workstation, Python 3.11.9, the project virtual environment, the dependencies in the revised freeze and the installed evaluation extra for Matplotlib. Keep the development reports, historical source ZIP, fitted TF-IDF JSON and pinned multilingual E5 installation under their original ignored artifact paths. Freeze verification also checks the training fixture, protocol, taxonomy, roles, implementation and recorded dependency versions.

~~~powershell
.\.venv\Scripts\python.exe -B scripts/evaluate_model_quality.py verify-original
.\.venv\Scripts\python.exe -B scripts/evaluate_model_quality.py verify --manifest configs/quality_freeze_15b1.json
.\.venv\Scripts\python.exe -B scripts/evaluate_exploratory.py validate
.\.venv\Scripts\python.exe -B scripts/evaluate_exploratory.py self-test
~~~

The separate CLI has fixed input and output locations and accepts one command. Failure returns a nonzero exit code. Keep private text out of shell commands and logs.

OWNER_PRIVATE_ROOT denotes the owner-provided private directory. For restored copies use the [portable verification procedure](FINAL_REPRODUCIBILITY_CI.md).

| Purpose | Path |
|---|---|
| Read-only frozen package | OWNER_PRIVATE_ROOT/exploratory-frozen-v1 |
| Create-once detailed result | OWNER_PRIVATE_ROOT/exploratory-results-v1/result.json |
| Validated CSV, PNG and SVG report | OWNER_PRIVATE_ROOT/exploratory-results-v1/report |
| Independent study, separate review gate | artifacts/model-evaluation/holdout.json |

For C.7, after owner authorization, use the following sequence. Preserve an existing result. A second run targeting it fails.

~~~powershell
.\.venv\Scripts\python.exe -B scripts/evaluate_exploratory.py validate
.\.venv\Scripts\python.exe -B scripts/evaluate_exploratory.py run
.\.venv\Scripts\python.exe -B scripts/evaluate_exploratory.py verify
.\.venv\Scripts\python.exe -B scripts/evaluate_exploratory.py report
~~~

## Frozen inputs and study design

The raw dataset manifest digest is b003331ac51afd41bd36eda19545e0bbbeaca98a55f4bff29fd9c461971a6b19. It fixes seven package file digests and the primary and sensitivity designations. Input validation checks paths, duplicate keys, source and family identity, ordering, complete judgment grids, numeric ranges, roles, groups and Unicode mention offsets against the existing contracts. Recomputed transitions and label-only ceilings must match the package. Both annotation files must have identical bytes.

The study comprises 12 candidate families, 20 jobs and 240 judgments per label variant, plus 40 requirement passages, 30 titles and 25 experience examples. The second AI review saw the original labels and prior development findings. Its report records that new-dataset predictions were unavailable. AI review covered 335 of 335 items. Completed human review covered 0 of 335. Independence is false and reviewer agreement is unmeasured.

Primary judgments are the fixed C.4 second-review labels. Sensitivity judgments are the original C.2 labels. Moving from sensitivity to primary changes 27 grades from 1 to 0, one from 0 to 1 and four from 2 to 1. The job pool and the 12 candidate families are shared. The exact historical role title ending in role_22 contributes to the 30-title analysis and is excluded in the prespecified 29-title analysis. The frozen audit also records near matches for role_01 and the title of job_08 and shared titles within the package. Structural cross-split checks remain active.

## Implementation and prediction boundary

All new evaluation code lives under scripts. The revised freeze recursively discovers Python files under src/careermatch. The independent holdout command retains its existing review and publication requirements.

| Module | Responsibility |
|---|---|
| evaluate_exploratory.py | CLI dispatch, isolated synthetic self-test and redacted failure output |
| exploratory/inputs.py | Package and manifest checks, source equality and label-free worker projections |
| exploratory/profiles.py | Restore only verified frozen files, check approved model resources and launch isolated workers |
| exploratory/worker.py | Execute the frozen scoring and extraction implementations and return complete predictions |
| exploratory/measures.py | Reduce stored orders and extraction outputs against reference labels |
| exploratory/result.py | Validate scores, components and provenance, reproduce metrics and publish |
| exploratory/report.py | Render tables and figures from the verified result |

The original manifest uses normalized SHA-256 019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0. The revised manifest uses cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38. Historical code comes from the pinned ZIP and its individual manifest-bound files. Each model generation runs in a separate isolated Python interpreter with the selected source root first. The workers verify the origin of imported CareerMatch modules. The historical worker receives local copies or hard links of the approved resources.

TF-IDF, E5 and weighted RRF use the historical legacy candidate representation and its corresponding retrieval channels. All hybrids use the established task profile constructor and role preference. Legacy uses weights 0.50, 0.35, 0.10 and 0.05 for retrieval, skills, experience and role. Both experimental versions use 0.40, 0.40, 0.15 and 0.05. RRF uses lexical weight 0.40, semantic weight 0.60 and k = 10. The original experiment uses its archived experience function. The revised experiment uses the revised interpreter.

The runner verifies the fitted TF-IDF artifact, training corpus identity, real local E5 backend, model fingerprint and pinned revision 614241f622f53c4eeff9890bdc4f31cfecc418b3. Workers use CPU inference, offline settings and in-memory retrieval indexes. They receive candidate ID, text, role and years, job ID, title and text, and extraction example IDs and text through an anonymous pipe. Reference fields stay in the parent process. Each method supplies one order over the full common pool per candidate. Both variants and all language analyses reuse those orders. Both role analyses reuse the same title predictions.

## Metric interpretation

- Binary relevance starts at grade 2. Precision@K divides hits by K, including short pools. Recall@K divides hits by all binary-relevant jobs in the considered pool. MRR uses the first binary-relevant job in the full considered order. Empty relevant sets yield zero recall and reciprocal rank.
- Primary NDCG@5 uses gain 2 raised to the grade minus 1, and discount 1/log2(rank + 1). Grade 1 contributes graded gain. Zero ideal DCG yields zero NDCG. Equal scores use ascending job ID, with missing scores last.
- Precision is reported at 1, 3, 5 and 10. Recall and NDCG are reported at 3, 5 and 10. Each analysis averages within candidate families and then across families. EN→EN, EN→TR, TR→EN and TR→TR restrict the existing order to jobs in the target language and recompute the reference denominator and ideal gains.
- Label-only primary and sensitivity macro Precision@5 ceilings are 0.350000 and 0.416667, with 21 and 25 binary-relevant pairs respectively. Directional zero-relevant counts are 0, 4, 2 and 1 in the direction order above for both variants. These cases stay in the macro average. The report supplies the relevant counts and ideal ceiling for each population. Different relevance densities limit comparisons of raw precision between datasets.
- Exact requirement keys contain passage ID, category and unordered alternative skills. Micro precision, recall and F1 derive from group TP, FP and FN. The false mandatory rate divides false required groups by max(1, number of non-required gold groups). The raw count and denominator are retained.
- Role accuracy includes unknown titles. Unknown abstention divides correctly unassigned unknown titles by all unknown reference titles and is null for an empty denominator. The two prespecified role subsets are reported separately.
- Experience kind and exact minimum use all examples, including null minima. Range accuracy uses examples with a gold maximum and requires both boundaries to match. Numeric minimum MAE uses only pairs with two numeric minima. Undefined rates and MAE are null. Counts accompany each denominator.
- Top-ten hybrid evidence includes retrieval-only proportion, available weight, assessable requirements and presence of skill, experience and role components. An available zero counts as present. A score describes relative order and carries no hiring-probability interpretation.
- Paired bootstrap intervals use 2,000 family-level draws with replacement, seed 15026, and the 2.5th and 97.5th percentiles. The contrasts are each experimental version minus legacy, revised minus original, and primary minus sensitivity for each fixed method. Each draw resamples paired differences. Intervals condition on this shared job pool and these AI-assisted judgments.

## Result, privacy and reporting

The exploratory-1 envelope records fingerprints of the runner, model resources, each method's predictions and the full result. It carries runtime metadata, ranking orders and scores, hybrid evidence, extraction predictions, per-family results, paired differences and timing. Validation regenerates all reported measures from the saved predictions and current frozen references. SHA-256 detects changes relative to verified inputs and internal inconsistencies. It does not authenticate the publisher.

Publication writes and flushes a temporary file in the destination directory, checks the inputs again and exclusively links it to the final name. Competing publishers cannot replace the winner. Normal failure and exception paths remove the temporary file. Abrupt process termination can leave an unlinked temporary filename for manual inspection. The output filesystem must support hard links. The reporting command stages its files before exposing the report directory. Keep the detailed prediction file and per-candidate reports private. Share aggregates only after owner review.

Reports cover both variants, all six methods, language directions, theoretical ceilings, extraction, evidence and bootstrap comparisons. Synthetic self-tests mark their figures and CSVs and write them under temporary test directories. Prior development measurements remain in the existing development reports. The exploratory evaluation has limited statistical precision and provides no independent human validation or real-world generalization estimate.
