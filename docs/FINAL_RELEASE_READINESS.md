# Release readiness following Task 16-F

**Local academic demonstration — conditionally ready.** Use a trusted local operator, the separately provisioned approved CPU runtime, the reviewed local model files, and loopback-only access. Use the synthetic demo when demonstrating the system without operational data. The bilingual workflows and repeat/cache checks passed. The results describe relative retrieval quality on the tested inputs. They provide no validation for recruitment or hiring decisions. A new host must pass its own model smoke and privacy checks.

**Public or sustained multi-user deployment — blocked.** Native parsing of untrusted files needs enforceable worker budgets and recovery. Model dependency migration, long-duration concurrency, resource governance, authentication, operator roles, network restrictions, deployment monitoring, provider permissions, data protection and independent backup require separate operational validation.

## Issue decisions

| Finding | Evidence and disposition |
|---|---|
| H01, H03 | 16-C verified named profiles and approved lexical initialization. The production default is legacy. Artifact loading and training-only fallback check the approved ID. Both configurations remain covered. |
| H02, H05 | The effective upload ceiling is enforced at UI and parser boundaries. Localized recovery for scanned resumes was verified in 16-B/16-D. Historical findings remain documented. |
| H04 | Open. The default 5 MiB ceiling, 30 pages, 20,000 PDF objects, 2,000 blocks per page and 200,000 extracted characters bound different stages. Native block extraction can allocate before post-extraction checks run. 16-B/E supervised ordinary files and negative cases in separate diagnostic workers. The live parser lacks an independent hard native-memory/time limit. Internet uploads or concurrent untrusted tenants require process isolation, enforceable CPU/memory/time limits and tested recovery. |
| H06 | Same-machine restoration verified, including an alternate owner-only directory, validated module origins and rejection of a changed result. Cross-device backup and recovery remain owner actions. |
| H07 | Open for deployment capacity. Correctness locks serialize ranking. At a 500-job ceiling the 16-E warm median was 465 ms, and at 20 jobs cached/uncached medians were 87.2/260.2 ms. Short concurrency waves of one, two and four clients were correct. Throughput was approximately eleven requests/s at 20 jobs, with a maximum 0.241 s queue wait. Keep snapshot validation and locking. No sustained multi-user service target has been demonstrated. |
| H08, B11 | The dated advisory review, editable installs, package resolution and lightweight tests validate the separate fixed installer procedure. The active developer and historical environments retain their recorded tools. Use a new environment for future provisioning and recheck advisories before each deployment. |
| B12 | Approved Transformers 4.57.6 is in six affected groups. Windows candidate 5.10.0 passed the fixed synthetic checks with a distinct cache identity. A production migration requires a separately versioned dependency and deployment decision. Do not mix runtime cache entries or relabel the historical evaluation. |
| H09 | Portable tracked ignore rules exclude generated tooling paths, coverage, databases and known private directories. An empty Git checkout tested positive examples and retained public fixtures. The pre-existing owner-specific path remains in the frozen historical evaluator. The relocation tool avoids using that literal as the resource location. |
| H10 | Python-level guard active in the Windows/Linux quality workflow, including ordinary Python subprocesses. Independent local Linux evidence includes OS-level network isolation. Isolated Python or native descendants of the hosted workflow need a separate OS egress policy if that stronger guarantee becomes a release requirement. |
| Cross-platform ordering | The approved Windows and Linux CPU runtimes use the same semantic cache identity. The 16-F same-text pair exchanged places under cross-platform floating-point variation. Keep cache stores local to a runtime/host. Exact cross-platform ordering is unverified outside the fixed synthetic cases. |

## Memory and operator actions

16-E observed 30 consecutive successful distinct candidates with all 600 job-vector lookups hitting, no E5 reinitialization and a working set rising from 859.0 to 861.2 MiB. The isolated reset probe measured 2,810.8 MiB of private commit both immediately before and after reset. A combined benchmark was stopped after 31.99 s at a sample of 3,626,258,432 private bytes, above the 3 GiB diagnostic budget. These measurements cover different workloads. They do not establish sustained growth attributable to unreachable objects. Allow several GiB of headroom for one local CPU worker, monitor commit and keep stress experiments isolated. The 16-E host had about 16 GiB of visible RAM. A universal minimum and capacity for multiple replicas remain unmeasured.

For local handover, provision the approved dependencies in a new venv, verify the exact assets, run the bilingual demo and lightweight gates, and keep owner data outside the checkout. Keep the original research interpreter separate. Copy the recovery inventory and private bytes to an independently controlled device, then verify a restore from that device. When considering public service, resolve H04, B12 and deployment-specific operational controls, and measure queueing and memory under sustained load with explicit targets.

## Handover gate

Task 16-G can begin as local academic **delivery review**, with the release boundaries above, after checking the operator's target machine and carrying the open items into sign-off. Publishing, remote CI, physical recovery and hiring validation have separate acceptance conditions. The project branch, index and scientific record are covered in the [reproducibility report](FINAL_REPRODUCIBILITY_CI.md); the [advisory report](FINAL_DEPENDENCY_SECURITY.md) records version-specific evidence.

## Target-machine decision after Task 16-G

On 2 December 2026 local academic demonstration acceptance passed on the available Windows machine using the separately provisioned approved CPU environment. Owner review and staging are the next repository decisions. A different target still needs its own rehearsal. Public distribution needs a license and privacy decision, and public deployment remains blocked. The earlier 16-F conditional decision above records the state before target-machine acceptance. [Final delivery checklist](FINAL_DELIVERY_CHECKLIST.md)
