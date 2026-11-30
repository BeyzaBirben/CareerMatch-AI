# Task 15 model changes and error analysis

The original Task 15-A study below describes experimental-1.1.0. For the subsequent fixed-weight comparison, corrected evaluation runner, operational coverage and selected freeze, see [Task 15-B.1](TASK_15B1_CORRECTIVE_HARDENING.md). Independent evaluation awaits separately authored and reviewed data.

The production reference is revision `a3e87448910efcf03634c87afa06c244710b0b10`. The reference run recorded original per-passage output, title decisions and complete job orders before developing the enhanced rules. Reproduce it with the protocol's `reference` command. The two profiles use the same approved TF-IDF and pinned multilingual E5. All examples below are synthetic development examples.

| Observed example | Original decision and cause | Experimental rule and check |
|---|---|---|
| `req-0`, “What you bring”, nested Python or Java, then SQL | Unclassified groups. The heading did not activate the mandatory section. | Recognize the heading, preserve the alternative group and offsets. The nested-list regression checks the two kinds of section transitions. |
| `req-3`, “Gerekli beceriler: Kotlin” followed by benefits | Kotlin was unclassified. Swift was uncertain. | Use a Turkish mandatory heading and terminate it at the benefits section. |
| `req-4`, Docker “is a plus” | Unclassified because the inline preference was unrecognized. | Interpret the positive preference locally and preserve negation. |
| `req-10/11`, English and Turkish onboarding | React uncertain, Pytest unclassified. | Recognize explicit learning language. The extraction run counts the actual outcomes per class. |
| `req-14/15`, Playwright | Absent from the original taxonomy. | Add a case-sensitive canonical skill. Verify positive mentions, compare source offsets and preserve the legacy taxonomy. |
| `title-0/2`, “Senior Backend Software Engineer” and “Staff Software Engineer — Storage” | Exact title matching failed on modifiers. | Consume recognized seniority, handle the bounded backend variant and preserve supported specialization. Unknown titles can still abstain. |
| Preferred, technology-specific and alternative years | A single minimum did not distinguish several of these scopes. | Parse numeric or supported written bounds, preserve scope and exclude nongeneral statements from mandatory general experience scoring. Conflicting interpretations abstain. |
| Irrelevant changes to contact headers | The legacy candidate representation allowed some field substitutions to alter scores and ordering. | Strip bounded, explicitly labelled leading contact lines from experimental retrieval input. Use the same professional text for both channels. Keep original text for skill evidence and user display. |
| `req-27`, “We go to a different building for lunch” | Lowercase “go” produced an uncertain Go mention. | Recorded as a residual skill-detection error. This study did not relax short-token matching or assert a universal disambiguation rule. |

The legacy catalog contains 101 skills and 195 declared alias entries. The experimental catalog has 102 and 196. Both have 25 canonical roles. The declared title variants increase from 34 to 35. Prefix and specialization handling are additional recognition rules, independent of the count of catalog entries. The two catalog versions are 1.0.0 and 1.1.0.

## Integration

`ModelResources(repo)` selects the legacy profile. To exercise the experimental service, pass `profile="experimental-1.1.0"` and a `Weights` object built from the frozen selection. The service shares model resources by profile and language. It prepares the candidate query in memory per request. Job preprocessing, encoder identity, storage permissions, freshness checks and geographic filtering use the established service path. The integration test exercises two consecutive calls on temporary demo storage and compares recommendations and job-cache reuse.

The enhanced interpreter retains unresolved alternatives and distinguishes learning from mandatory or preferred skills. A partial job description can still yield a high relative retrieval score with little assessable evidence. The candidate header rule covers supported labels at the beginning of a document. Names embedded in prose, unlabelled contact blocks and demographic fairness are outside the tested contrast. Experience rules do not infer years from seniority. Results and known failure rates are in [the development evaluation](FINAL_MODEL_EVALUATION.md).
