# Final architecture and release audit

**Decision.** The local legacy recommendation workflow is supported by the source trace and the passing software suite. Final delivery remains conditional. The named 1.1.0 service can use different weights from its frozen namesake, a deployed upload-limit override is ineffective, and browser, resource-bound and clean-install acceptance remain open. The saved scientific results verified. See the [issue register](FINAL_ISSUE_REGISTER.md), [test matrix](FINAL_TEST_MATRIX.md) and [hardening plan](FINAL_HARDENING_PLAN.md).

### Baseline and method

On 30 November 2026, HEAD, local main and the local origin/main reference all resolved to `3e48f2c747c0c062d17e5403a465f6d13bf223ae`. The branch was `feature/final-hardening`. Merge #15 includes CI fix `2587ad1`. Initial status, untracked-file listing via status, and index showed no pending work. The Git inventory contained 310 files, including 131 under src, 88 under tests, 37 under docs and 30 under scripts. The two data entries are project scaffolding. Local-only resources are outside that count.

The audit used the project graph for navigation, a tracked-file inventory, Python syntax/import inspection, checked-in configuration, tests and direct reads along the UI-to-storage and research paths. Three read-only probes inspected named profile construction, a process-local upload limit and propagation of an image-only parser warning. Full Windows tests and authoritative read-only verifiers ran in the existing environment. No private text or provider records are used as examples. This is source and offline runtime evidence. Browser rendering, deployment ACLs, vulnerability advisories and live-source availability require different evidence.

### System boundaries

```mermaid
flowchart LR
  Browser[Browser session] --> UI[Streamlit app and Workflow]
  UI --> Candidate[CandidateService]
  Candidate --> Parse[In-memory PDF or DOCX parsing]
  Parse --> Skills[CandidateProfile and skill evidence]
  Skills --> UI
  UI --> Rec[RecommendationService]
  Rec --> Plan[QueryPlanner and local filters]
  Rec --> Pool[Fresh pool snapshot]
  Rec -->|explicit live_if_due| Sync[SyncCoordinator]
  Sync --> Discovery[JobDiscoveryService]
  Discovery -->|fixed public feed and IDs| Jobicy[Jobicy]
  Boards[Lever and Greenhouse adapters] -. permission gate .-> Discovery
  Sync --> DB[(Local SQLite)]
  Pool --> DB
  Rec --> Resources[Shared model resources]
  Resources --> Lex[TF-IDF]
  Resources --> Sem[Local pinned E5]
  Sem -->|jobs only| DB
  Lex --> Hybrid[RRF and structured evidence]
  Sem --> Hybrid
  Hybrid --> Rec
  Rec --> UI
  Historical[Offline evaluation CLI] --> Frozen[Manifests and owner-managed results]
```

### Recommendation workflow

```mermaid
flowchart TD
  A[Upload bytes and filename] --> B[Type and resource validation]
  B --> C[Extract PDF blocks or DOCX body]
  C --> D[Normalize and construct candidate]
  D --> E[Extract canonical skills and evidence]
  E --> F[Review skills and select roles]
  F --> G[Validate preferences and prepare plan]
  G --> H{Authorized refresh and due?}
  H -->|yes| I[Fetch generic feed and verify IDs]
  I --> J[Write public job and status observations]
  H -->|no| K[Read local snapshot]
  J --> K
  K --> L[Require fresh active and filter eligibility]
  L --> M{Eligible pool?}
  M -->|empty| N[Return specific empty status]
  M -->|yes| O[Build lexical and semantic job indexes]
  O --> P[Encode candidate and rank both channels]
  P --> Q[Fuse ranks and assess structured evidence]
  Q --> R[Combine available components and break ties]
  R --> S{Same eligible versions?}
  S -->|no| T[Return pool_changed]
  S -->|yes| U[Present items, coverage and limitations]
  U --> V[Revalidate at display and aggregate skill gaps]
  V --> W[Replace or clear session workflow]
```

| Transition | Source, contract and lifetime |
|---|---|
| 1–2. Upload and validation | `ui/app.uploaded` stores bytes and filename in session `Workflow.upload`. `CandidateService.analyze_resume → parsing.service.parse_resume → validation.validate_upload` checks plain filename, bounded bytes, extension/signature and MIME when supplied. UI supplies bytes and filename. Invalid input becomes a safe code. |
| 3–5. Extract, normalize, profile | `pdf_parser.extract_pdf` returns page/block text and warnings. `docx_parser.extract_docx` walks paragraphs and table cells. `normalization.normalize_text` uses NFC and whitespace/control handling. `ParsedResume → create_candidate_profile → CandidateProfile`. Page layout and original file bytes are not fields on the profile. Original upload remains in session. |
| 6–8. Skill decisions | `skills.service.extract_profile_skills → SkillExtractor.extract` returns canonical mentions and context. Positive mentions contribute deduplicated evidence spans into clean text. Negation, learning, uncertainty and ambiguous aliases affect acceptance. `ui.app.profile_page → Workflow.edit/confirm` records accepted, excluded and additional skills, rejects contradictory sets and invalidates old results. No skill claim is a credential verification. |
| 9–11. Roles and planning | Suggestions from `QueryPlanner.prepare` need user selection. `preferences_page/Workflow.confirm` constructs `SearchPreferences`, `SearchFilters`, `RecommendationOptions`. `recommend_async → prepare/build` produces `CandidateSearchProfile` then `JobSearchPlan`. Missing role and invalid input return separate statuses. Local query phrases can describe the candidate and are excluded from the public result plan field. |
| 12–13. Discovery and storage | `RecommendationService._sync` checks due state only on explicit live-if-due. `SyncCoordinator.run → JobDiscoveryService.fetch_jobicy` uses generic predefined scope and selected public IDs. Staging feed/status writes are fenced. Local mode goes directly to `services.pool.read_pool → JobRepository.fresh_snapshot`. Demo uses an injected transport and a separate temporary DB. |
| 14–15. Freshness and filters | `freshness.assess` computes checked time, deadline and fresh-active status. `providers.service.assess_listing` combines geographic assessment with `selection.filter_job`. Unknown and incompatible are counted separately. A deterministic identity-hash sample bounds the eligible pool at 500 by default. Ranking selection can omit eligible jobs. |
| 16–18. Retrieval | `ModelResources.ranker → HybridRanker.build_index/assess`; `rank_job_index` and `rank_semantic_job_index` produce identity-aligned ranks/cosines. `SemanticEncoder.encode_candidate` never calls the persistent cache. `encode_jobs` can reuse validated job vectors. `fusion.fuse` works on the selected identities. |
| 19–20. Evidence and rank | `RequirementInterpreter.interpret`, `prepare_evidence`, `match_skills/experience/role`, `scoring.combine` and `HybridRanker.rank` produce `HybridMatch`, coverage, basis, reasons and explanations. Unknown experience differs from zero years. Missing requirements differ from an assessed mismatch. |
| 21–22. Serialize and present | `RecommendationService._rank` compares selected versions against a second snapshot. `present` maps current entry and match into `RecommendationItem`. `RecommendationResult` includes safe operational metrics, excludes the plan by default. `ui.results.visible/card` checks expiry/fingerprint and displays rank, relative score, available weight, source, geography, timestamps and detail. |
| 23–24. Gaps and cleanup | `ui.results.gap_page/gaps` aggregates per-job required/preferred counts, skips unassessed jobs, deduplicates within each job. `ui.app.reset/switch` and `Workflow.replace` replace candidate state, advance widget generation and invalidate results. Session reset releases application references. Physical memory erasure and browser cache erasure were not measured. |

### Subsystem inventory

Paths below refer to `src/careermatch/` unless qualified. The appendix lists the actual module stems. Test evidence and pending cases are mapped in the companion matrix.

| Subsystem | Interface and consumers | Direct dependencies, state and failure boundary |
|---|---|---|
| Configuration and contracts | `config.Settings`, `schemas` facade, contract models and enums feed parsing, filters, providers and results | Pydantic/settings, dotenv, explicit field/UTC/URL validation, stable identity and safe errors. Frozen model objects can still hold nested collections. External JSON is revalidated at defined entry points. See H02. |
| Dataset governance | `data.cli`, acquisition/loader/audit/reporting serve standalone dataset CLIs | Local CSV, review policy, approved access and aggregate reports. Separate from UI training or inference. Ignore raw data and restrict artifact access. |
| Parsing | `parse_resume` and `create_candidate_profile` feed CandidateService | PyMuPDF, python-docx and lxml. Memory-only, typed errors. 5 MiB, 30 PDF pages, 20,000 objects, 2,000 blocks/page, 200,000 characters, 256 ZIP entries, 20 MiB expanded, 8 MiB/entry, ratio 100. NFC preserves bilingual text. No OCR, complex reading order is heuristic. |
| Skills and planning | Extractor, taxonomy, evidence spans, profile preparation, role suggestions, query builder and optimizer supply the UI and ranker | Versioned skills/roles JSON, bounded aliases and controlled role phrases. Session changes can remove confirmed eligibility. Job requirements and candidate self-report carry different meanings. |
| Lexical matching | TfidfBaseline, artifact persistence, job index and ranking | sklearn/SciPy/NumPy, approved synthetic corpus, L2 word 1–2 grams, max 20,000 features, sublinear TF, min_df 1, max_df 1.0. JSON integrity and model identity checks. No per-candidate fitting. H03 covers cold initialization. |
| Semantic matching | SemanticEncoder and LocalE5Backend feed semantic job index | Verified local `intfloat/multilingual-e5-small`, revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Offline Transformers, safetensors, remote code disabled. Query/passage prefixes, default chunk 384 with overlap 32, max 64 chunks/document, batch 16, 384-dimensional output. Per-chunk unit vectors, mean then unit-normalize again. Inner product gives cosine. Missing or unsuitable assets fail explicitly. |
| Hybrid | `HybridRanker`, enhanced and revised rankers consume identical job identities | Average tied ranks, lexical .40 / semantic .60, k=10. Uninformative channels lose weight, no lexical overlap contributes zero. Normalized RRF is combined with skill, experience and role evidence. Available-weight policy renormalizes observed components. No components yields no numeric score. Descending available score then job identity breaks ties. A high retrieval-only score says nothing about qualification. |
| ATS and Jobicy | ProviderRegistry, board adapters, JobicyProvider, PublicHttp and JobDiscoveryService return normalized listings, statuses and partial outcomes | Fixed HTTPS hosts, verified TLS, redirects disabled, bounded streaming JSON, limited attempts/backoff and shared pacer. Public Jobicy permits configured local operations. All four ATS boards disabled with unresolved permissions. Local filters never imply work authorization. |
| Storage and cache | Database, JobRepository, SyncCoordinator, SQLiteJobCache and maintenance serve discovery, ranking and status | sqlite3, schema migration table, WAL, busy timeout, FK cascade, immediate write transactions. Cache key includes job ID, passage hash and encoder fingerprint. Validate checksum, dtype, dimensions, finite values and unit norm. No persistent candidate key. Retention and purges operate on jobs/history/cache. |
| Services | CandidateService, RecommendationService, ModelResources | Typed options top-K 1–50, default 10. Lazy initialization, resource lock and one ranking worker. An injected encoder requires demo storage. Ranking uses an empty execution Context and request-local counters. Model errors, storage failures, interrupted/partial sync, empty/filter/geography outcomes and changed pool are distinguished. Unexpected exceptions yield a generic failure, limiting diagnosis. |
| Streamlit | Root `app.py` dispatches eight pages through `ui.app.main`; result rendering delegates to `ui.results` | Streamlit session state owns candidate data. `cache_resource` owns reusable services keyed by source. Test-encoder demo and real-E5 demo are separate from operational storage. Localhost, telemetry off, details hidden. Links restricted to original Jobicy HTTPS job URLs. Focus, zoom and cross-browser layout need a real browser. |
| Research and tooling | Evaluation protocol/freeze/study/holdout plus `scripts/exploratory` validate packages, resources and results | Frozen files, archived original sources, comparison report and private owner package are separate from ordinary setup. Reports use Matplotlib Agg. Optional real-model workflow is explicitly dispatched. No research scoring was requested or run here. |

### Operational boundaries and data contracts

Status verification targets four hours, with a one-hour minimum and six-hour active TTL. The default budget is three batches of at most 100 IDs. An observation exactly at TTL is stale. A failed attempt does not extend previous confirmation. Same-time conflicts favor closed over unknown over active. Sync distinguishes discovery and status transactions, records partial work, fences leases, persists backoff and can mark an abandoned owner interrupted on recovery. Missing feed membership is insufficient to mark a job closed. The last pool check limits inconsistency during ranking; a later display rerun revalidates. Matches and gaps revalidate when their Streamlit pages render. The UI labels the snapshot and last verification time. No periodic expiry callback was found for an idle tab, so an already-rendered view can persist until a rerun. Test the idle-tab transition in D. An external posting can close between observations.

Jobicy allows at most six configured queries, two pages, 18 attempts, 1,000 records, 4 MiB per response, 60 seconds deadline and two retries with 1.1 s pacing. Cursor handling belongs to the adapter, offset validation to the ATS path. Rates and permissions are local policy snapshots. Provider requests carry public feed parameters or job IDs. The recommendation path does not hand the generated candidate query, profile, contact details or vector to the HTTP client. Source name and original link remain visible. Geographic compatibility describes posting evidence only.

`ContractModel` forbids extras, revalidates instances, disallows nonfinite numbers and masks validation inputs. Field-specific strict types protect resource limits. Where intentional, normalization maps aliases, UTC timestamps and optional empty fields to the common contract. Candidate text and excerpts are privileged in-memory inputs; ordinary exports redact them. Matched/missing canonical skill lists and explanations in recommendation output remain candidate-derived and should stay in the user session. `SessionResult` exports a sanitized model dump, but `RecommendationResult.status` itself is a string and `RecommendationItem` trusts several upstream invariants. Validate at the publishing boundary if results ever become externally writable. Models for experimental input/results add schema, provenance and hash checks.

### Coupling, maintainability and deployment

Production imports evaluation fixtures on a cold lexical start (H03). UI demo resources import helpers from the checkout's scripts directory; normal documented installation is editable from the repo root. Wheel-only distribution would also need configs, assets and a replacement for test-fixture discovery. No wheel deployment is advertised. The historical runner assumes an owner-specific directory (H06). Legacy Settings retains a Jooble secret field, with no operational Jooble provider. Avoid removing facades, optional adapters or historical CLIs based on low call counts.

A static graph of tracked src imports showed no cycle among direct unconditionally imported top-level modules. Including deferred/type-only imports produced groups for embeddings cache/encoder, skills taxonomy/normalization, planning models/query builder/optimizer/role suggester and evaluation freeze/holdout. Type guards and local imports change when these edges execute. The test suite did not surface an import failure. PDF parsing temporarily changes process-wide MuPDF diagnostic settings under a lock; local E5 initialization sets offline environment flags and CPU thread count process-wide. The adapter intentionally shares pacing, and the service serializes ranking. These are concurrency and measurement boundaries, not evidence of cross-session leakage.

### Security and privacy inventory

| Threat | Evidence classification and boundary |
|---|---|
| Upload spoofing, malformed/encrypted files, archive expansion, path traversal and XML entities | Existing mitigations: signature/extension validation, entry/path/link and actual-byte checks, bounded expansion/nodes/depth, XML parser with DTD/entities/network disabled. PDF native allocation before application postchecks remains suspected (H04). No exploit tests performed. |
| Unsafe deserialization, SQL injection and corrupted vectors | Reviewed user-facing paths use validated JSON, bounded arrays, safe model files, fixed SQL and bound data parameters. DB verifies schema/mode, provides integrity/FK checks, and cache validates payloads. Corrupted/untrusted OS or library is outside these application guarantees. |
| SSRF, unsafe redirect, unauthorized live request, hostile provider text | Host/path/request builders and board gates constrain traffic, redirect following disabled, TLS retained, environment proxies disabled. Plain-text rendering and HTML escaping protect dynamic fields; original-link validation is separate. CI egress regression protection is incomplete (H10). |
| Candidate persistence, logs, secrets and cross-session exposure | Session-owned upload/profile, excluded fields, redacted errors, generic service messages and job-only storage mitigate leakage. No tracked sensitive filename hit or credential signature hit in the narrow scan. Application ACLs, OS dumps, hosting logs, injected instrumentation, browser extensions and eventual erasure are unverified or outside local application control. |
| Dependency flaws, local file permissions and private evaluation leakage | Advisory status unverified (H08). SQLite is local and unencrypted. Parent-directory creation requests 0700 where supported; existing directory/backup ACLs depend on owner and OS. Private assets must stay out of Git. Path literals were detected in five tracked files including historical examples and the runner. No credentials or personal path values are reproduced. |

### Evidence for release and academic claims

On the existing Windows Python 3.11.9 environment, 1,300 tests passed in 57.97 s. Ruff, pip check and all three verifier commands exited 0. Coverage.py was unavailable in the project environment. No line or branch percentage was measured. Standard CI retains `.[dev,baseline,evaluation]` with offline model flags. Task 15-E previously exercised a fresh Linux copy and an externally disconnected suite. This audit did not observe a new remote workflow. Test evidence by path, independently recorded command results and open acceptance gates are in the matrix.

Frozen development used synthetic cases for selection. The later prediction-blind exploratory evaluation used 12 synthetic candidate families and 20 job families, 335/335 AI-reviewed items, 0/335 completed human reviews, independence false and agreement unmeasured. Primary NDCG@5 reported in the final decision was 0.825296 for RRF, 0.799853 for legacy and 0.769575 for 1.2.0. The development advantage did not transfer to primary exploratory hybrid ordering. Declines in extraction/experience measures remain in the record. Tests establish programming behavior; operational Jobicy observations establish retrieval/freshness behavior at a point in time. Neither validates hiring outcomes. Named-profile H01 is in the service constructor; there is no evidence that it changed the frozen runs.

The recorded cache experiment measured 10.944419 s cold and 0.055898 s warm for vector preparation for 20 public jobs. It excluded model loading and job selection. End-to-end startup, queue wait, candidate inference, UI reruns and memory require the separate benchmark in the plan. The index and the fresh pool may be rebuilt on requests even on cache hits.

### Documentation and hygiene

The audit compared README and SETUP with both workflows, ARCHITECTURE and STREAMLIT_UI with page dispatch, and the parsing, skill, planning, TF-IDF, semantic, hybrid, public provider, Jobicy, storage, cache and service guides with their entry points and configs. The evaluation protocol, final decision and academic summary use distinct measurement populations. Historical task sections retain obsolete present-tense statements (e.g. ARCHITECTURE Task 03 says the parser/provider/ranker are pending; SETUP Task 01 reports seven historical tests). Read those as dated milestones. Put current setup, safety limits and supported modes first during final editorial review. H01 conflicts with the final decision's named service defaults. H02, H05 and H06 affect operational instructions. The published cache speedup already discloses its timing boundary.

Git ignores datasets, resumes, environment files, SQLite and normal sidecars, model/vector artifacts and private outputs in designated roots. A narrow tracked-file scan matched no such files or common token/private-key signatures. It is not a complete secrets/history audit. Local tool ignores depend on clone configuration (H09). Python, TOML, YAML (.yml), Markdown and the revised manifest have explicit LF attributes. Historical file checks include both normalized digests and raw-byte pins. Preserve both as specified. No production database inspection was needed to count active jobs; this report makes no live inventory claim.

### Source inventory appendix

The following lists are derived from the tracked file set at the audited revision. Package paths are relative to the repository root. The table includes runtime modules, optional paths and scripts used solely by historical reproduction.

| Directory | Modules |
|---|---|
| `scripts` | `benchmark_hybrid.py`, `benchmark_storage.py`, `check_embedding_cache.py`, `check_job_providers.py`, `check_jobicy.py`, `check_recommendations.py`, `check_storage.py`, `compare_matching_models.py`, `download_dataset.py`, `download_embedding_model.py`, `evaluate_embeddings.py`, `evaluate_exploratory.py`, `evaluate_hybrid.py`, `evaluate_hybrid_ablation.py`, `evaluate_model_quality.py`, `evaluate_skills.py`, `evaluate_tfidf.py`, `inspect_dataset.py`, `recommendation_demo.py`, `smoke_embedding_model.py`, `smoke_jobicy_matching.py`, `sync_jobs.py`, `verify_streamlit_ui.cjs` |
| `scripts/exploratory` | `inputs.py`, `measures.py`, `profiles.py`, `report.py`, `result.py`, `worker.py` |
| `src/careermatch` | `config.py`, `schemas.py` |
| `src/careermatch/contracts` | `base.py`, `enums.py`, `identity.py`, `models.py`, `validation.py` |
| `src/careermatch/data` | `acquire.py`, `audit.py`, `cli.py`, `embeddings.py`, `loader.py`, `privacy.py`, `reporting.py` |
| `src/careermatch/evaluation` | `annotations.py`, `experiment.py`, `extraction.py`, `freeze.py`, `holdout.py`, `operational.py`, `protocol.py`, `reference.py`, `reporting.py`, `study.py` |
| `src/careermatch/matching` | `corpus.py`, `evaluation.py`, `exceptions.py`, `metrics.py`, `models.py`, `persistence.py`, `preprocessing.py`, `ranking.py`, `tfidf_baseline.py` |
| `src/careermatch/matching/embeddings` | `acquisition.py`, `backend.py`, `cache.py`, `chunking.py`, `config.py`, `encoder.py`, `evaluation.py`, `exceptions.py`, `model_loader.py`, `models.py`, `preprocessing.py`, `ranking.py`, `validation.py` |
| `src/careermatch/matching/hybrid` | `config.py`, `enhanced.py`, `evaluation.py`, `evidence.py`, `explanations.py`, `fusion.py`, `models.py`, `ranking.py`, `requirements.py`, `revised.py`, `scoring.py` |
| `src/careermatch/parsing` | `docx_parser.py`, `exceptions.py`, `limits.py`, `models.py`, `normalization.py`, `pdf_parser.py`, `service.py`, `validation.py` |
| `src/careermatch/planning` | `exceptions.py`, `filters.py`, `models.py`, `profile.py`, `query_builder.py`, `query_optimizer.py`, `role_catalog.py`, `role_suggester.py`, `service.py`, `validation.py` |
| `src/careermatch/providers` | `adapters.py`, `config.py`, `http.py`, `models.py`, `normalization.py`, `records.py`, `selection.py`, `service.py` |
| `src/careermatch/providers/jobicy` | `adapter.py`, `config.py`, `eligibility.py`, `models.py`, `normalizer.py` |
| `src/careermatch/services` | `candidate.py`, `models.py`, `pool.py`, `recommendation.py`, `resources.py` |
| `src/careermatch/skills` | `context.py`, `evaluation.py`, `evidence.py`, `exceptions.py`, `extractor.py`, `matching.py`, `models.py`, `normalization.py`, `service.py`, `taxonomy.py` |
| `src/careermatch/storage` | `database.py`, `embedding_cache.py`, `freshness.py`, `maintenance.py`, `policy.py`, `repository.py`, `sync.py` |
| `src/careermatch/ui` | `app.py`, `i18n.py`, `presentation.py`, `resources.py`, `results.py`, `session.py` |

### Configuration and contract lookup

The normal installation uses core Streamlit/Pydantic/HTTPX and PDF/DOCX/XML dependencies plus dev, baseline and evaluation for CI. Optional groups are data (acquisition), pdf (explicit parser dependencies), embeddings (Torch and the local E5 stack), ml (broader optional ML tools) and storage (SQLAlchemy). The operational database actually uses standard-library sqlite3. The real-model workflow is a separate manual dispatch. Configuration ownership is split between Streamlit server settings, Settings loaded from the working directory's optional dotenv file, validated catalog/limits JSON and immutable model config. This split matters for H02. Trusted local storage paths may be absolute so disposable demo databases can be used. They are not supplied by the resume or remote listing.

| Boundary | Field-level interpretation and checks |
|---|---|
| Candidate and evidence | CandidateProfile validates offsets against clean text; EvidenceSpan validates the span. Serialization hides sensitive fields by default, with a deliberate internal context for full data. Revalidation and safe exceptions apply even to input model instances. Public output and access to an in-memory Python object have different trust levels. |
| Candidate decisions and filters | SearchPreferences defaults use_detected_skills and approve_keywords to false. An explicitly empty accepted set and an unspecified set are distinct planner inputs. Query language and selected roles are validated. SearchFilters rejects contradictory remote/work-mode choices. Optional unknown city, type or posting date cannot satisfy a corresponding strict filter. A known negative predicate overrides an unknown one. |
| Job and provider observations | CanonicalJob normalizes identity and validates source metadata. ProviderStatus and job source_state distinguish live, demo and other provenance. Geographic assessment is compatible, incompatible or unknown; conflicting restrictions remain unknown. A status attempt has its own timestamp and outcome, separate from last verified status. |
| Recommendation and scores | Options enforce strict top-K; unknown experience stays None. Available weight, configured/effective weights and retrieval validity carry distinct information. One tied/uninformative channel can be dropped. No qualified evidence means the relative score alone is insufficient. Result.plan and ResumeAnalysis.profile/extraction are excluded by default. |
| Evaluation | Holdout strict models reject extras and nonfinite results, bound scores and counters, and require review declarations. Exploratory verification checks exact paths, contents, label variant bindings, result envelope and resource fingerprints. Enabled evaluation procedures and eligibility for independent-human claims are separate constraints. |

The index below names model families and their local Pydantic validator/serializer methods. An empty hook column indicates validation through typed fields, inherited constraints or helper functions. Dataclasses such as ParsingLimits, Freshness, SyncReport and CacheMetrics are accounted for in the subsystem trace.

| File | Models and enums | Declared validation/serialization hooks |
|---|---|---|
| `src/careermatch/config.py` | Settings | — |
| `src/careermatch/contracts/base.py` | ContractModel | protect_validation_inputs, reject_extra_fields |
| `src/careermatch/contracts/enums.py` | WorkMode, EmploymentType, SourceState, DescriptionQuality, CVFileType, ProviderStatusCode, ProviderErrorCode, EvidenceField | — |
| `src/careermatch/contracts/models.py` | EvidenceSpan, CandidateProfile, CanonicalJob, RankedJob, SearchFilters, ProviderStatus | validate_span, normalize_file_type, validate_evidence_offsets, serialize_profile, validate_job_metadata, deduplicate_reason_codes, validate_skill_categories, unique_enum_filters, validate_query_values, validate_remote_filter, validate_status |
| `src/careermatch/evaluation/annotations.py` | Strict, Mention, Group, Passage, Title, Years, Labels | consistent |
| `src/careermatch/evaluation/holdout.py` | Strict, Agreement, Review, PRF, RoleMetrics, YearsMetrics, Extraction, Coverage, Stability, Case, Result | reviewed |
| `src/careermatch/evaluation/protocol.py` | Record, Job, Candidate, Dataset | complete |
| `src/careermatch/matching/corpus.py` | TrainingCorpus | require_explicit_approval |
| `src/careermatch/matching/embeddings/config.py` | EmbeddingConfig | strict_fixed_values, consistent_limits |
| `src/careermatch/matching/embeddings/exceptions.py` | EmbeddingErrorCode | — |
| `src/careermatch/matching/embeddings/models.py` | SemanticWarning, SemanticMatch | consistent_score |
| `src/careermatch/matching/evaluation.py` | EvaluationJob, RetrievalCase | — |
| `src/careermatch/matching/exceptions.py` | MatchingErrorCode | — |
| `src/careermatch/matching/hybrid/config.py` | Weights, HybridRankingConfig | unit_total, check_groups |
| `src/careermatch/matching/hybrid/evidence.py` | CandidateEvidence | — |
| `src/careermatch/matching/hybrid/models.py` | Requirement, JobRequirements, RetrievalComponent, SkillObservation, SkillMatch, Components, EvidenceAssessment, Quality, HybridMatch | check_support, consistent_evidence |
| `src/careermatch/matching/metrics.py` | RetrievalMetrics | — |
| `src/careermatch/matching/models.py` | TfidfConfig, MatchingLimits, CorpusMetadata, ModelMetadata, MatchWarning, LexicalContribution, BaselineMatch | valid_ngrams |
| `src/careermatch/parsing/exceptions.py` | ParseErrorCode, ParseWarning | — |
| `src/careermatch/parsing/models.py` | ExtractionMethod, ParsedResume | validate_metadata, serialize_result |
| `src/careermatch/planning/exceptions.py` | PlanningErrorCode | — |
| `src/careermatch/planning/models.py` | PlanStatus, RoleSource, QueryType, SeniorityPreference, PlanningWarning, SearchPreferences, RoleGroupEvidence, RoleSuggestion, RoleSelection, CandidateSearchProfile, JobSearchQuery, JobSearchPlan | check_sizes, check_approval_sets, check_query_shape, check_plan_status |
| `src/careermatch/planning/role_catalog.py` | RoleCategory, CoreSkillGroup, RoleDefinition, RoleCatalog | unique_skills, check_variants, check_definition, check_catalog |
| `src/careermatch/providers/config.py` | Board, BoardCatalog, FetchLimits | check_board, unique_boards |
| `src/careermatch/providers/jobicy/config.py` | FeedQuery, FeedRequest, StatusRequest, TaxonomyRequest, JobicyLimits, JobicyConfig | — |
| `src/careermatch/providers/jobicy/models.py` | ApiResponse, AppliedFilters, FeedPage, IncomingJob, Salary, ListingMetadata, FeedListing, GeographyAssessment, QueryResult, StatusEntry, IncomingStatus, StatusPage, AvailabilityResult, LocationTerm, IndustryTerm, FeedDiscovery | check_success, check_page, check_range |
| `src/careermatch/providers/models.py` | Outcome, Capabilities, FetchStats, BoardResult, DiscoveryResult | — |
| `src/careermatch/providers/selection.py` | FilterOutcome | — |
| `src/careermatch/services/models.py` | RecommendationConfig, RecommendationOptions, SessionResult, ResumeAnalysis, PoolSummary, RecommendationItem, RecommendationResult | — |
| `src/careermatch/skills/evaluation.py` | EvaluationCase | — |
| `src/careermatch/skills/exceptions.py` | SkillErrorCode | — |
| `src/careermatch/skills/models.py` | SkillCategory, MentionStatus, SkillWarning, SkillMention, SkillExtractionResult | serialize_mention |
| `src/careermatch/skills/taxonomy.py` | LanguageVariant, SkillDefinition, SkillTaxonomy | validate_alias_rules, validate_integrity |
| `src/careermatch/storage/database.py` | StorageConfig | consistent |
