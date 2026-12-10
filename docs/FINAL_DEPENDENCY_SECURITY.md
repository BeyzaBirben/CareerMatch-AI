# Dependency security and runtime compatibility

Audit snapshot collected on 1 December 2026. The application checkout used 64-bit CPython 3.11.9 on Windows. The historical environment is separately preserved. The advisory review covers the three B11/B12 distributions. Transitive inventory below records installed versions without asserting that every package has been audited.

## Which installation supports which operation?

| Operation | Direct dependencies and installation boundary |
|---|---|
| Overview and settings | Streamlit, Pydantic and pydantic-settings. Project contracts import pydantic-core, supplied at Pydantic's exact required version. The UI imports the recommendation service at startup. Its lexical imports require NumPy, SciPy and scikit-learn even before a user requests rankings. A clean core import originally failed on SciPy after pip check succeeded. All three are now core requirements. The baseline extra remains accepted for existing install commands. |
| PDF, DOCX and transport | PyMuPDF, python-docx and lxml are core. The pdf extra is a compatibility alias for parser dependencies. HTTPX supports provider transports, including injected mock transports. No provider authorization follows from installing it. |
| TF-IDF | NumPy, SciPy and scikit-learn. The lexical constraints pin the three versions bound to the approved representation. Initialization checks the training corpus and model identity. |
| CPU E5 | The embeddings extra adds Torch, sentence-transformers, Transformers, huggingface-hub, safetensors and sentencepiece. The fast tokenizer comes through Transformers and is pinned for approved CPU comparisons. Real inference requires separately verified, explicitly acquired weights. |
| Storage | sqlite3 comes with Python. Job-vector operations use NumPy. SQLAlchemy remains an optional storage extra. The service uses sqlite3 directly. |
| Evaluation and reporting | Numerical stack and Matplotlib via the evaluation extra. The synthetic self-test also uses pytest. Normal CI collects reporting tests. |
| Development | pytest, Ruff and respx via dev. Coverage 7.18.0 was installed separately for measurement. CI installs dev, baseline and evaluation together. |
| Other tooling and builds | The data extra supplies huggingface-hub for acquisition. The ml extra adds pandas and sentence-transformers for general ML work. setuptools and wheel provide editable build metadata. pip provisions the environment. Docker, Git, Graphify and browser tooling are operator tools outside the Python application requirements. |
| Historical verification | The detached checkout and its archived interpreter, exact distribution inventory, frozen source, model, corpus and owner-supplied input/result files. The current extras cannot reconstruct private evidence. |

## Advisory results

PyPI version metadata yielded 12 pip, five setuptools and eleven Transformers entries. Linking aliases in both directions yields six, three and six advisory groups respectively, matching the 15 groups reported in 16-B. The table uses GHSA's affected range where available. A last-affected bound identifies the last listed affected release. It supplies no explicit fixed release. Severity comes from the linked advisory as distributed by OSV. [PyPI pip 24.0](https://pypi.org/pypi/pip/24.0/json) · [setuptools 78.1.0](https://pypi.org/pypi/setuptools/78.1.0/json) · [Transformers 4.57.6](https://pypi.org/pypi/transformers/4.57.6/json)

| Installed distribution | Advisory and aliases | Affected | Fixed | Severity | Condition |
|---|---|---|---|---|---|
| pip 24.0 | [GHSA-4xh5-x5gv-qwph](https://osv.dev/vulnerability/GHSA-4xh5-x5gv-qwph) CVE-2025-8869, PYSEC-2026-1795 | < 25.3 | 25.3 | MODERATE | Fallback extraction of an untrusted source distribution during installation. |
| pip 24.0 | [GHSA-6vgw-5pg2-w6jp](https://osv.dev/vulnerability/GHSA-6vgw-5pg2-w6jp) CVE-2026-1703, PYSEC-2026-1796 | < 26.0 | 26.0 | LOW | Installing an untrusted wheel with unsafe destination paths. |
| pip 24.0 | [GHSA-58qw-9mgm-455v](https://osv.dev/vulnerability/GHSA-58qw-9mgm-455v) CVE-2026-3219, PYSEC-2026-2875 | < 26.1 | 26.1 | MODERATE | Installing an ambiguously formatted package archive. |
| pip 24.0 | [GHSA-jp4c-xjxw-mgf9](https://osv.dev/vulnerability/GHSA-jp4c-xjxw-mgf9) CVE-2026-6357, PYSEC-2026-2876 | < 26.1 | 26.1 | MODERATE | Post-install self-check in an environment containing untrusted code. |
| pip 24.0 | [GHSA-wf93-45jw-7689](https://osv.dev/vulnerability/GHSA-wf93-45jw-7689) CVE-2026-8643, PYSEC-2026-196 | < 26.1.2 | 26.1.2 | MODERATE | Installing a wheel with unsafe entry-point metadata. |
| pip 24.0 | [GHSA-qwm4-qh6w-59xr](https://osv.dev/vulnerability/GHSA-qwm4-qh6w-59xr) CVE-2026-13346, PYSEC-2026-3721 | < 26.2.0 | 26.2.0 | MODERATE | Using an index that supplies ambiguously encoded download URLs. |
| setuptools 78.1.0 | [GHSA-5rjg-fvgr-3xxf](https://osv.dev/vulnerability/GHSA-5rjg-fvgr-3xxf) BIT-setuptools-2025-47273, CVE-2025-47273, PYSEC-2025-49 | < 78.1.1 | 78.1.1 | HIGH | Legacy PackageIndex download of untrusted content. |
| setuptools 78.1.0 | [GHSA-h35f-9h28-mq5c](https://osv.dev/vulnerability/GHSA-h35f-9h28-mq5c) BIT-setuptools-2026-59890, CVE-2026-59890, PYSEC-2026-3447 | < 83.0.0 | 83.0.0 | MODERATE | Building a source distribution on a normalization-sensitive macOS filesystem. |
| setuptools 78.1.0 | [GHSA-xmj3-9gf7-h52w](https://osv.dev/vulnerability/GHSA-xmj3-9gf7-h52w)  | ≥ 38.2.2, < 84.1.0 | 84.1.0 | LOW | Legacy Windows wheel installation with untrusted namespace metadata. |
| transformers 4.57.6 | [PYSEC-2025-217](https://osv.dev/vulnerability/PYSEC-2025-217) CVE-2025-14929 | ≤ 5.0.0-rc0 | Unspecified | CVSS:3.0/AV:L/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H | Converting an untrusted X-CLIP checkpoint. No conversion in E5 inference. |
| transformers 4.57.6 | [GHSA-69w3-r845-3855](https://osv.dev/vulnerability/GHSA-69w3-r845-3855) CVE-2026-1839, PYSEC-2026-2288 | < 5.0.0rc3 | 5.0.0rc3 | MODERATE | Invoking the Trainer workflow on unsafe inputs. |
| transformers 4.57.6 | [GHSA-29pf-2h5f-8g72](https://osv.dev/vulnerability/GHSA-29pf-2h5f-8g72) CVE-2026-4372, PYSEC-2026-2289 | < 5.3.0 | 5.3.0 | HIGH | Loading an untrusted causal-model configuration. |
| transformers 4.57.6 | [GHSA-fgcw-684q-jj6r](https://osv.dev/vulnerability/GHSA-fgcw-684q-jj6r) CVE-2026-5241, PYSEC-2026-2290 | < 5.5.0 | 5.5.0 | HIGH | Initializing a LightGlue model from untrusted configuration. |
| transformers 4.57.6 | [GHSA-x9r9-c232-4q39](https://osv.dev/vulnerability/GHSA-x9r9-c232-4q39) CVE-2026-80047, PYSEC-2026-4174 | ≥ 4.49.0, ≤ 5.8.1 | Unspecified | HIGH | Loading custom generation code. The service has no generation endpoint. |
| transformers 4.57.6 | [GHSA-xrqw-3rrv-vx5w](https://osv.dev/vulnerability/GHSA-xrqw-3rrv-vx5w) CVE-2026-9856, PYSEC-2026-3929 | < 5.10.0 | 5.10.0 | HIGH | Exporting a model with untrusted chat-template names. |

## Remediation decisions

**B11.** Fresh Windows environments and the Linux lightweight image used pip 26.3 and setuptools 84.2.1 from PyPI. Both version-specific PyPI vulnerability lists were empty on the query date. Editable metadata generation, dependency resolution, installation of the relevant extras, pip check and full lightweight regression succeeded. The build-system floor now requires setuptools 84.1 or later in the isolated backend. The documented bootstrap selects the tested versions. Installation still assumes trusted packages, indexes and a trusted bootstrap interpreter. There is no independently signed, hash-locked wheel set. The original active environment still has pip 24.0 and setuptools 78.1.0. Provision a new environment before accepting external packages. Retain the historical interpreter for read-only verification. [pip 26.3](https://pypi.org/pypi/pip/26.3/json) · [setuptools 84.2.1](https://pypi.org/pypi/setuptools/84.2.1/json)

**B12.** Model acquisition and the loader bind the reviewed revision, check the manifest, validate the module list and mean-token pooling configuration, disallow auto-mapped code, and load local safetensors with remote code disabled. The application exposes no trainer, custom generation, conversion, LightGlue, causal-model loading or model export to candidates. The installed package is affected. Local model provenance, restricted inputs and offline execution limit exposure. Reachability through a future loader or a compromised host is still possible.

The 5.10.0 candidate clears the highest explicit fix listed for the six groups. Its version-specific PyPI advisory list was empty at query time. It needs huggingface-hub >=1.5,<2, conflicting with the approved embeddings extra's <1 requirement. The isolated candidate used the base application with individually installed model dependencies including hub 1.33.0. pip check passed for that configuration. No change was made to the production embeddings extra. The GHSA and PYSEC fixed ranges for LightGlue and Trainer vary. For Trainer, PYSEC lists 5.0.0 as fixed versus GHSA’s 5.0.0rc3. For LightGlue, PYSEC stops at 5.2.0 while GHSA lists 5.5.0 as fixed. The candidate exceeds both sources’ bounds. [Transformers 5.10.0 metadata](https://pypi.org/pypi/transformers/5.10.0/json)

## Numerical comparison on Windows CPU

The predeclared absolute tolerance was 0.00001 with zero relative tolerance. Token IDs, chunk strings, ordering and categorical outputs had to match exactly. Both environments used the same verified E5 revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, Torch 2.15.0+cpu, sentence-transformers 5.7.0, safetensors 0.8.0, tokenizers 0.22.2 and NumPy 2.4.6. Each test used an isolated synthetic database or in-memory inputs. The long Turkish query crossed a chunk boundary. English passages included two identical jobs supplied in reverse identity order.

| Comparison | Observed |
|---|---|
| Token IDs, query/passage prefixes and overlapping chunk text | Exact match for every chunk |
| Attention-mask-aware mean pooling | Two unequal-length padded inputs on each Windows CPU runtime. Independently masked the last hidden states, divided by the unpadded token count and L2-normalized. Maximum difference from both real encoder outputs was 0. |
| Four 384-dimensional normalized float32 vectors | All finite, maximum absolute difference 0 |
| Ranked raw cosine similarities | Maximum absolute difference 0 |
| Full semantic order including duplicate job text | demo:a, demo:b, demo:c in both environments |
| PDF in English and DOCX in Turkish | Three complete recommendation items per language, all fields equal across runtimes, including component scores, requirement evidence, explanations and order |
| Cache hits and forced recomputation | Same-runtime repeated and recomputed items passed the script's equivalence checks in both languages |
| Runtime-bound semantic cache key | Approved `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953`, candidate `f9e5b261eeb919d43ac38243da41ec4e9955bb5c195d474c352200aec00c5d7c` |

The duplicate-text jobs had slightly different computed scores within each real-model run. The Windows runtimes agreed exactly on them; the separate regression tests also exercise the exact-score tie policy. The Linux cross-platform result is recorded in the [reproducibility report](FINAL_REPRODUCIBILITY_CI.md).

Equal synthetic outputs support a separately versioned migration trial. Two languages and one fixed semantic workload cannot establish scientific equivalence on the historical population. Keep the candidate outside the production configuration and use its own cache identity. B12 remains open in the deployed-version decision. No private scoring took place.

## Resolved package inventory

Entries are distribution versions. A dash means absent. These snapshots cover the active Windows environment, clean core, quality/reporting, approved CPU, candidate CPU and clean Linux lightweight and CPU environments. Transitive versions can differ by platform and installation date. The editable project is identified by version only.

| Distribution | Active | Core | Quality/report | Approved CPU | Candidate | Linux quality | Linux approved CPU |
|---|---|---|---|---|---|---|---|
| altair | 6.3.0 | 6.3.0 | 6.3.0 | 6.3.0 | 6.3.0 | 6.3.0 | 6.3.0 |
| annotated-doc | — | — | — | — | 0.0.7 | — | — |
| annotated-types | 0.8.0 | 0.8.0 | 0.8.0 | 0.8.0 | 0.8.0 | 0.8.0 | 0.8.0 |
| anyio | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 |
| attrs | 26.1.0 | 26.1.0 | 26.1.0 | 26.1.0 | 26.1.0 | 26.1.0 | 26.1.0 |
| careermatch-ai | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 | 0.1.0 |
| certifi | 2026.10.23 | 2026.11.20 | 2026.11.20 | 2026.11.20 | 2026.11.20 | 2026.11.20 | 2026.11.20 |
| charset-normalizer | 3.5.2 | 3.5.3 | 3.5.3 | 3.5.3 | 3.5.3 | 3.5.3 | 3.5.3 |
| click | 8.5.1 | 8.5.1 | 8.5.1 | 8.5.1 | 8.5.1 | 8.5.1 | 8.5.1 |
| cloudpickle | 3.1.3 | 3.1.3 | 3.1.3 | 3.1.3 | 3.1.3 | 3.1.3 | 3.1.3 |
| colorama | 0.4.6 | — | 0.4.6 | 0.4.6 | 0.4.6 | — | — |
| contourpy | 1.3.3 | — | 1.3.3 | — | — | 1.3.3 | 1.3.3 |
| coverage | — | — | 7.18.0 | — | — | 7.18.0 | 7.18.0 |
| cycler | 0.12.1 | — | 0.12.1 | — | — | 0.12.1 | 0.12.1 |
| filelock | 4.2.4 | — | — | 4.2.4 | 4.2.4 | — | 4.2.4 |
| fonttools | 4.69.1 | — | 4.69.1 | — | — | 4.69.1 | 4.69.1 |
| fsspec | 2026.9.0 | — | — | 2026.9.0 | 2026.9.0 | — | 2026.9.0 |
| h11 | 0.16.0 | 0.16.0 | 0.16.0 | 0.16.0 | 0.16.0 | 0.16.0 | 0.16.0 |
| hf-xet | — | — | — | — | 1.8.0 | — | 1.8.0 |
| httpcore | 1.0.9 | 1.0.9 | 1.0.9 | 1.0.9 | 1.0.9 | 1.0.9 | 1.0.9 |
| httpx | 0.28.1 | 0.29.0 | 0.29.0 | 0.29.0 | 0.29.0 | 0.29.0 | 0.29.0 |
| huggingface-hub | 0.36.2 | — | — | 0.36.2 | 1.33.0 | — | 0.36.2 |
| idna | 3.20 | 3.20 | 3.20 | 3.20 | 3.20 | 3.20 | 3.20 |
| iniconfig | 2.3.1 | — | 2.3.1 | — | — | 2.3.1 | 2.3.1 |
| itsdangerous | 2.2.0 | 2.2.0 | 2.2.0 | 2.2.0 | 2.2.0 | 2.2.0 | 2.2.0 |
| jinja2 | 3.1.6 | 3.1.6 | 3.1.6 | 3.1.6 | 3.1.6 | 3.1.6 | 3.1.6 |
| joblib | 1.6.0 | 1.6.0 | 1.6.0 | 1.6.0 | 1.6.0 | 1.6.0 | 1.6.0 |
| jsonschema | 4.26.0 | 4.26.0 | 4.26.0 | 4.26.0 | 4.26.0 | 4.26.0 | 4.26.0 |
| jsonschema-specifications | 2025.9.1 | 2025.9.1 | 2025.9.1 | 2025.9.1 | 2025.9.1 | 2025.9.1 | 2025.9.1 |
| kiwisolver | 1.5.1 | — | 1.5.1 | — | — | 1.5.1 | 1.5.1 |
| lxml | 6.1.3 | 6.2.1 | 6.2.1 | 6.2.1 | 6.2.1 | 6.2.1 | 6.2.1 |
| markdown-it-py | — | — | — | — | 4.3.0 | — | — |
| markupsafe | 3.0.4 | 3.0.4 | 3.0.4 | 3.0.4 | 3.0.4 | 3.0.4 | 3.0.4 |
| matplotlib | 3.11.2 | — | 3.11.2 | — | — | 3.11.2 | 3.11.2 |
| mdurl | — | — | — | — | 0.1.2 | — | — |
| mpmath | 1.3.0 | — | — | 1.3.0 | 1.3.0 | — | 1.3.0 |
| narwhals | 2.28.0 | 2.30.0 | 2.30.0 | 2.30.0 | 2.30.0 | 2.30.0 | 2.30.0 |
| networkx | 3.6.1 | — | — | 3.6.1 | 3.6.1 | — | 3.6.1 |
| numpy | 2.4.6 | 2.4.6 | 2.4.6 | 2.4.6 | 2.4.6 | 2.4.6 | 2.4.6 |
| packaging | 26.3 | 26.4 | 26.4 | 26.4 | 26.4 | 26.4 | 26.4 |
| pandas | 3.1.1 | 3.1.2 | 3.1.2 | 3.1.2 | 3.1.2 | 3.1.2 | 3.1.2 |
| pillow | 13.0.0 | 13.0.0 | 13.0.0 | 13.0.0 | 13.0.0 | 13.0.0 | 13.0.0 |
| pip | 24.0 | 26.3 | 26.3 | 26.3 | 26.3 | 26.3 | 26.3 |
| pluggy | 1.7.0 | — | 1.7.0 | — | — | 1.7.0 | 1.7.0 |
| protobuf | 7.36.2 | 7.36.2 | 7.36.2 | 7.36.2 | 7.36.2 | 7.36.2 | 7.36.2 |
| pyarrow | 26.0.1 | 26.0.1 | 26.0.1 | 26.0.1 | 26.0.1 | 26.0.1 | 26.0.1 |
| pydantic | 2.14.3 | 2.14.4 | 2.14.4 | 2.14.3 | 2.14.3 | 2.14.4 | 2.14.3 |
| pydantic-core | 2.50.4 | 2.50.5 | 2.50.5 | 2.50.4 | 2.50.4 | 2.50.5 | 2.50.4 |
| pydantic-settings | 2.16.3 | 2.16.3 | 2.16.3 | 2.16.3 | 2.16.3 | 2.16.3 | 2.16.3 |
| pydeck | 0.9.3 | 0.9.3 | 0.9.3 | 0.9.3 | 0.9.3 | 0.9.3 | 0.9.3 |
| pygments | 2.21.0 | — | 2.21.0 | — | 2.21.0 | 2.21.0 | 2.21.0 |
| pymupdf | 1.28.2 | 1.28.2 | 1.28.2 | 1.28.2 | 1.28.2 | 1.28.2 | 1.28.2 |
| pyparsing | 3.3.3 | — | 3.3.3 | — | — | 3.3.3 | 3.3.3 |
| pytest | 9.2.0 | — | 9.2.0 | — | — | 9.2.0 | 9.2.0 |
| python-dateutil | 4.0.0 | 4.0.0 | 4.0.0 | 4.0.0 | 4.0.0 | 4.0.0 | 4.0.0 |
| python-docx | 1.2.0 | 1.2.0 | 1.2.0 | 1.2.0 | 1.2.0 | 1.2.0 | 1.2.0 |
| python-dotenv | 1.2.4 | 1.2.4 | 1.2.4 | 1.2.4 | 1.2.4 | 1.2.4 | 1.2.4 |
| python-multipart | 0.0.34 | 0.0.34 | 0.0.34 | 0.0.34 | 0.0.34 | 0.0.34 | 0.0.34 |
| pyyaml | 6.0.4 | — | — | 6.0.4 | 6.0.4 | — | 6.0.4 |
| referencing | 0.37.0 | 0.37.0 | 0.37.0 | 0.37.0 | 0.37.0 | 0.37.0 | 0.37.0 |
| regex | 2026.11.23 | — | — | 2026.11.30 | 2026.11.30 | — | 2026.11.30 |
| requests | 2.34.2 | 2.34.2 | 2.34.2 | 2.34.2 | 2.34.2 | 2.34.2 | 2.34.2 |
| respx | 0.23.1 | — | 0.23.1 | — | — | 0.23.1 | 0.23.1 |
| rich | — | — | — | — | 15.0.0 | — | — |
| rpds-py | 2026.9.1 | 2026.9.1 | 2026.9.1 | 2026.9.1 | 2026.9.1 | 2026.9.1 | 2026.9.1 |
| ruff | 0.17.5 | — | 0.17.6 | — | — | 0.17.6 | 0.17.6 |
| safetensors | 0.8.0 | — | — | 0.8.0 | 0.8.0 | — | 0.8.0 |
| scikit-learn | 1.9.1 | 1.9.1 | 1.9.1 | 1.9.1 | 1.9.1 | 1.9.1 | 1.9.1 |
| scipy | 1.17.1 | 1.17.1 | 1.17.1 | 1.17.1 | 1.17.1 | 1.17.1 | 1.17.1 |
| sentence-transformers | 5.7.0 | — | — | 5.7.0 | 5.7.0 | — | 5.7.0 |
| sentencepiece | 0.2.3 | — | — | 0.2.3 | 0.2.3 | — | 0.2.3 |
| setuptools | 78.1.0 | 84.2.1 | 84.2.1 | 84.2.1 | 84.2.1 | 84.2.1 | 84.2.1 |
| shellingham | — | — | — | — | 1.5.4 | — | — |
| starlette | 1.10.0 | 1.10.0 | 1.10.0 | 1.10.0 | 1.10.0 | 1.10.0 | 1.10.0 |
| streamlit | 1.67.0 | 1.67.0 | 1.67.0 | 1.67.0 | 1.67.0 | 1.67.0 | 1.67.0 |
| sympy | 1.14.0 | — | — | 1.14.0 | 1.14.0 | — | 1.14.0 |
| threadpoolctl | 3.8.0 | 3.8.0 | 3.8.0 | 3.8.0 | 3.8.0 | 3.8.0 | 3.8.0 |
| tokenizers | 0.22.2 | — | — | 0.22.2 | 0.22.2 | — | 0.22.2 |
| torch | 2.15.0+cpu | — | — | 2.15.0+cpu | 2.15.0+cpu | — | 2.15.0+cpu |
| tqdm | 4.70.1 | — | — | 4.70.1 | 4.70.1 | — | 4.70.1 |
| transformers | 4.57.6 | — | — | 4.57.6 | 5.10.0 | — | 4.57.6 |
| typer | — | — | — | — | 0.29.3 | — | — |
| typing-extensions | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 | 4.16.0 |
| typing-inspection | 0.4.5 | 0.4.5 | 0.4.5 | 0.4.5 | 0.4.5 | 0.4.5 | 0.4.5 |
| tzdata | 2026.6 | 2026.6 | 2026.6 | 2026.6 | 2026.6 | 2026.6 | 2026.6 |
| urllib3 | 2.8.0 | 2.8.0 | 2.8.0 | 2.8.0 | 2.8.0 | 2.8.0 | 2.8.0 |
| uvicorn | 0.54.0 | 0.55.0 | 0.55.0 | 0.55.0 | 0.55.0 | 0.55.0 | 0.55.0 |
| watchdog | 7.1.0 | 7.1.1 | 7.1.1 | 7.1.1 | 7.1.1 | 7.1.1 | 7.1.1 |
| websockets | 17.4 | 17.4 | 17.4 | 17.4 | 17.4 | 17.4 | 17.4 |
| wheel | — | 0.48.0 | 0.48.0 | 0.48.0 | 0.48.0 | 0.48.0 | 0.48.0 |
