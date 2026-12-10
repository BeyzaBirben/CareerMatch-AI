# Historical reproduction environment

On 30 November 2026 the dedicated Windows reproduction checkout passed all three authoritative verification commands before the first bound production edit. Its detached HEAD is `3e48f2c747c0c062d17e5403a465f6d13bf223ae`. The active development branch is `feature/final-hardening`. The revised verifier dynamically enumerates Python files under src and compares the interpreter, runtime packages and fixture fingerprints. Run it in the preserved checkout when validating the historical experiment.

| Identity | SHA-256 |
|---|---|
| Original model manifest | `019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0` |
| Revised model manifest | `cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38` |
| Original source archive, raw | `06b88be90c3cb1e499614d9ff11fc16b10b0f1f26c3e14d108e6a8d95a79f594` |
| Original development report, raw | `de7e082aea87587bd596ff287b2a75e1479006fd9c725fc23dda0bb7fa462d91` |
| Revised development report, raw | `d68819df9c21f6734c3b23d993b7d9dfb1177588805660848088a4b5ef4970fd` |
| Approved TF-IDF artifact, raw | `5925f3e3a25bf689c7915565212fb34a472ea2b52986030b31b0222191566079` |
| Approved multilingual E5 manifest, raw | `d660a8efa3b494abce17458df5507797c0d7a2e57f0b177503ac4568e33e53ed` |
| Published exploratory result, raw | `f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f` |

### Preservation and recovery procedure

1. An owner-only recovery directory was created under local application data, outside the checkout and cloud sync. The destination had 342,699,089,920 free bytes before copying. Its ACL grants the current user and SYSTEM access with inheritance from the parent disabled. Keep the private location, executable paths, per-file hashes and package inventory in its local `recovery.json`.
2. Create an independent local Git clone with `git clone --no-local --no-checkout`, then check out the exact commit detached in that clone. Match the historical working-copy bytes for each tracked path, including line endings. All 310 tracked paths have individual raw hashes in the recovery record. The model manifests additionally contain the historical per-file normalized hashes. The protocol normalizes CRLF for selected source comparisons and carries separate historical fixture fingerprints. Preserve both representations.
3. Restore byte-for-byte copies of the original archive, both development reports, lexical artifact, all 22 approved E5 directory files, the eight frozen-package files and all 40 files of the published result directory. Preserve relative names and SHA-256 values from the private inventory. The E5 revision is `614241f622f53c4eeff9890bdc4f31cfecc418b3`. The production database is unnecessary and was excluded.
4. The local Python 3.11.9 base installation was copied separately. Its own interpreter created a fresh venv without pip bootstrapping. Existing third-party distribution files were copied offline. The copied editable-install path points to the detached checkout's src directory. The recovery record stores exact original and historical executables and all 82 discovered distribution entries, including project metadata. Verify the interpreter's base prefix, venv prefix, search paths, package names/versions and actual module files after restoration. All 12 probed modules, including CareerMatch, evaluation code, NumPy, torch and Transformers, resolved inside the preserved tree.
5. Historical runtime pins include NumPy 2.4.6, SciPy 1.17.1, scikit-learn 1.9.1, torch 2.15.0+cpu, transformers 4.57.6, sentence-transformers 5.7.0, Pydantic 2.14.3 and safetensors 0.8.0. On relocation, re-create the environment and point the editable path at the restored source. A moved Windows venv or its console launchers can retain absolute paths. Use the recorded interpreter and validate origins again.

From the detached source directory, use the recovery record's interpreter as `$historicalPython`:

```powershell
& $historicalPython -I -B scripts/evaluate_model_quality.py verify-original
& $historicalPython -I -B scripts/evaluate_model_quality.py verify --manifest configs/quality_freeze_15b1.json
& $historicalPython -I -B scripts/evaluate_exploratory.py verify
```

The first command verified the archive and development binding. The second verified the revised source and environment. The third verified the existing result through the historical verifier's literal owner path. Each returned **0**. The three commands also returned 0 in the original checkout before edits.

**Independent private restore.** A fourth run used the preserved interpreter and the owner-local `verify_restored.py` launcher. It rebinds only the three in-process private path constants before importing the result module, then executes the unmodified historical CLI with `verify`. A Python audit hook rejects file opens and directory traversals under the original private root and active checkout. It reads the byte-identical restored inputs and verifies the same pinned hashes. The launcher returned **0**. Use `& $historicalPython -I -B $restoredLauncher` with the path in the recovery directory. The path-bound ordinary run and this relocated-input run provide distinct evidence. No scoring, training or prediction publication is involved.

Both copies occupy the same Windows volume. This protects against changes in the active checkout but offers no independent physical disaster recovery. No second-device recovery, other-OS restoration, physical erasure or equivalent runtime on another machine was demonstrated. Keep future production dependency changes in a separate versioned environment.
