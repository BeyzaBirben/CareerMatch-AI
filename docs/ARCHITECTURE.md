# System architecture

The application runs in one local Streamlit server process. Each browser session has a Workflow. Model resources and job data are shared per source. The demo source uses temporary storage, a mock provider transport and the ordinary recommendation service. The following views describe the final implementation. Earlier development notes follow them.

## 1. Application and service boundaries

```mermaid
flowchart TD
  User --> UI[Streamlit and session Workflow]
  UI --> CS[CandidateService]
  CS --> P[PDF and DOCX parsers]
  P --> X[Skill extraction]
  X --> CP[CandidateProfile]
  CP --> Confirm[Role and preference confirmation]
  Confirm --> RS[RecommendationService]
  RS --> D[Permission-aware discovery]
  D --> DB[(SQLite job repository)]
  DB --> RS
  RS --> MR[ModelResources]
  MR --> L[TF-IDF]
  MR --> M[Local multilingual E5]
  L --> R[Weighted RRF]
  M --> R
  R --> H[Structured hybrid ranking]
  H --> V[Final snapshot validation]
  V --> UI
  UI --> Cards[Ranked cards and evidence]
```

CandidateService parses and analyzes an upload. RecommendationService accepts the resulting profile, confirmed preferences and options. ModelResources initializes the approved lexical artifact or its training-only fallback, then loads a verified E5 encoder as needed. The model lock protects shared ranking state. A changed job snapshot can invalidate an otherwise complete ranking.

## 2. Candidate analysis

```mermaid
flowchart LR
  Upload[PDF or DOCX] --> Validate[Name, size and structure]
  Validate --> Extract[Extract text blocks or ordered DOCX content]
  Extract --> Normalize[Normalize text]
  Normalize --> Skills[Taxonomy aliases and context]
  Skills --> Profile[Skills with source evidence]
  Profile --> Review[Accept, confirm or exclude]
  Review --> Prefs[Confirm roles and search filters]
```

The parser returns typed errors and warnings for invalid, protected or image-only input. The session holds a short-lived candidate profile and its evidence. Replacing an upload invalidates dependent choices and results.

## 3. Job acquisition and storage

```mermaid
flowchart LR
  Policy[Provider permissions] --> Fetch[Authorized adapter or demo transport]
  Fetch --> Validate[Bound response and validate fields]
  Validate --> Canon[Normalize CanonicalJob and geography]
  Canon --> Store[(SQLite repository)]
  Status[Provider status observation] --> Store
  Store --> Filter[Permission, status, freshness and user filters]
  Filter --> Pool[Bounded candidate-specific pool]
```

A local request reads stored observations. Explicit synchronization uses provider policy, pacing and status observations. A remote job can still have geographic restrictions. The service selects at most 500 eligible jobs for ranking. Before publication it rechecks the selected snapshot.

## 4. Recommendation and explanation

```mermaid
flowchart TD
  Q[Candidate text and approved choices] --> Lex[TF-IDF cosine]
  Jobs[Same selected job identities] --> Lex
  Q --> Sem[E5 cosine]
  Jobs --> Sem
  Lex --> Fuse[Rank fusion]
  Sem --> Fuse
  Q --> Evidence[Skill, role and experience evidence]
  Jobs --> Evidence
  Fuse --> Score[Available-weight hybrid score]
  Evidence --> Score
  Score --> Sort[Order and Top-K]
  Sort --> Check[Validate final job snapshot]
  Check --> Show[Publish items and explanations]
  Check --> Discard[Discard stale items]
```

The ranker constructs evidence and explanations while forming items. The service publishes them only after snapshot validation. The UI checks freshness again while results are displayed.

## 5. Persistent embedding cache

```mermaid
flowchart LR
  Job[Permitted stored job] --> Key[Job ID, passage fingerprint and encoder ID]
  Key --> Read[Lookup and validate stored vector]
  Read -->|valid| Hit[Reuse job vector]
  Read -->|absent, corrupt or incompatible| Encode[Encode passage locally]
  Encode --> Save[Store validated job vector]
  Hit --> Index[Request job index]
  Save --> Index
  Edit[Changed text or encoder identity] --> Key
```

The cache validates job provenance, dimension, bytes, checksum and norm. Job removal and revocation affect permitted reuse. Keep caches local to the host and runtime. Across platforms a near tie switched order even with matching dependency fingerprints.

## 6. Candidate privacy

```mermaid
flowchart LR
  CV[Uploaded CV] --> Session[Session profile, evidence and preferences]
  Session --> Local[Local ranking]
  Local --> Session
  Plan[Allowed provider query parameters] --> Provider[Authorized provider]
  Provider --> Jobs[(Jobs, observations and job vectors)]
  Jobs --> Local
  Clear[Clear candidate data] --> Session
```

The authorized adapter builds a request from permitted filters and feed parameters. Raw CV bytes, candidate text, evidence and candidate embeddings stay outside provider payloads and the persistent job cache. Clearing one session removes application access to its candidate and results. Physical memory erasure is outside the tested guarantee.

## 7. Evaluation and model decision

```mermaid
flowchart LR
  Dev[Public development fixtures] --> Select[Development comparisons and weight choice]
  Select --> Freeze[Frozen implementations and manifests]
  Freeze --> Runner[Historical runner]
  Reference[AI-assisted synthetic references] --> Metrics[Ranking and extraction metrics]
  Runner --> Predictions[Saved predictions]
  Predictions --> Metrics
  Metrics --> Report[Verified aggregate report]
  Report --> Decision[Retain legacy in the application]
```

Development guided model selection. The exploratory comparison used two reference variants with the same predictions. This handover verified the saved result. Follow the [package and entry-point inventory](FINAL_PROJECT_SUMMARY.md) and [historical verification procedure](HISTORICAL_REPRODUCIBILITY.md) for the implementation and its provenance.

## Historical development notes

### Original architecture overview

Python 3.11 ve Streamlit uygulamasında `app.py`, `careermatch.ui` paketini açar. Arayüz, CV analizini `CandidateService` ve öneri üretimini `RecommendationService` üzerinden yürütür. Aşağıdaki görev bölümleri geliştirme sırasını belgeler.

| Konum | Sorumluluk |
|---|---|
| `app.py` | Streamlit giriş noktası |
| `src/careermatch/ui/` | İki dilde sayfalar, aday oturumu, paylaşılan servisler ve sonuçların güncellik kontrolü |
| `src/careermatch/config.py` | Ortam ayarları ve gizli anahtar tipi |
| `src/careermatch/services/` | CV işleme ve sıralama servisleri |
| `src/careermatch/providers/` | İlan sağlayıcı adaptörleri |
| `src/careermatch/storage/` | SQLite saklama ve önbellek |
| `src/careermatch/evaluation/` | Bağımsız deney ve değerlendirme hattı |
| `configs/` | Paylaşılabilir yapılandırma örnekleri |
| `tests/` | Birim, entegrasyon ve ileride uçtan uca testler |

Her tarayıcı oturumunun `Workflow` nesnesi kendine aittir. Aynı kaynağı kullanan oturumlar model kaynaklarını paylaşır. Demo modları ayrı geçici depolar kullanır. İş eşleşmeleri ve beceri açığı sayfaları kaydedilmiş sonuçları göstermeden önce yerel havuzun geçerliliğini denetler. [Arayüz mimarisi ve iş akışı](STREAMLIT_UI.md)

Gerçek CV, API anahtarı, ham/işlenmiş veri ve model dosyaları Git dışında tutulur.
Kurulum sırasında API isteği yapılmaz, veri seti veya model indirilmez.

## Görev 02 — Veri inceleme katmanı

`src/careermatch/data/` üç CSV'yi ayrı okur; kalite, gizlilik ve sınırlı embedding
kontrollerini arayüzden bağımsız yürütür. `loader.py`, `audit.py`,
`embeddings.py`, `privacy.py`, `reporting.py` ve `acquire.py` sorumlulukları ayırır.
`scripts/inspect_dataset.py` ve `scripts/download_dataset.py` ince CLI girişleridir.

Gerçek indirme çözümlenmiş izin/gizlilik kaydı ve sabit commit gerektirir.
Model, sağlayıcı, uygulama veya CI işlevi bu görevde değiştirilmemiştir.

## Görev 03 — Ortak veri sözleşmeleri

`src/careermatch/schemas.py` CandidateProfile, CanonicalJob, RankedJob,
SearchFilters, ProviderStatus ve ortak enum'ların public import arayüzüdür.
`contracts/` altındaki modüller doğrulama, UTC dönüşümü, kalıcı iş kimliği ve
güvenli serileştirme kurallarını paylaşır. Sözleşmeler datasetten bağımsızdır.
CV'nin varsayılan dışa aktarımı metadata ile sınırlıdır; tam iç kullanım açık
serialization context'i gerektirir. Ayrıntılar: [DATA_CONTRACTS.md](DATA_CONTRACTS.md).
Parser, sağlayıcı HTTP kodu ve sıralama algoritması henüz eklenmemiştir.

## Görev 04 — Bellekte CV okuma

`src/careermatch/parsing/` dosya/ZIP/XML doğrulaması, kaynak sınırları,
PDF sayfa/blok okuma, DOCX paragraf/tablo sırası ve metin normalizasyonunu ayırır.
`parse_resume` ParsedResume döndürür; `create_candidate_profile` mevcut veri
sözleşmesini değiştirmeden metni ve uyarıları bellekte aktarır.
CV metni varsayılan temsil/JSON'da gizlenir; dosya ve ham metin loglanmaz.
OCR, çıkarım modelleri ve UI bağlantısı bu aşamada yoktur.
Ayrıntılar: [CV_PARSING.md](CV_PARSING.md).

## Görev 05 — Açıklanabilir beceri çıkarımı

`src/careermatch/skills/` sürümlü taksonomi, literal eşleşme, EN/TR bağlam
kuralları, exact Unicode EvidenceSpan ve doğrulanmış profil zenginleştirmeyi ayırır.
`configs/skills_taxonomy.json` alias ve belirsizlik kurallarının kaynağıdır.
SkillExtractor yalnızca olumlu açık ifadeleri detected_skills'e alır; kullanıcı
confirmed_skills listesi otomatik değiştirilmez. Kanıtlar orijinal clean_text'e
bağlıdır. İlan metninden required/preferred sınıflaması henüz yapılmaz.
`scripts/evaluate_skills.py` yalnızca sentetik değerlendirme yapar.
Ayrıntılar: [SKILL_EXTRACTION.md](SKILL_EXTRACTION.md).

## Görev 06 — Aday arama profili ve sorgu planlama

`src/careermatch/planning/` mevcut CandidateProfile ve SearchFilters sözleşmelerini
kullanarak CV metni içermeyen CandidateSearchProfile ve JobSearchPlan oluşturur.
`configs/job_roles.json` 25 teknik rolün sürümlü çekirdek/destek gruplarını içerir.
Tespit, kullanıcı onayı, rol önerisi ve rol seçimi ayrı tutulur; rol onayı yoksa
sorgu oluşturulmaz. Sorgular katalog başlıkları ve onaylı becerilerle sınırlıdır.
Dışa aktarım sınırı UUID ve CV içeriğini taşımaz; sağlayıcı HTTP işlemi yapmaz.
QueryPlanner önceki beceri sonuçlarını yeniden kullanır. UI, TF-IDF, embedding,
sıralama ve sağlayıcı adaptörleri bu görevin dışında kalır.
Ayrıntılar: [CANDIDATE_QUERY_PLANNING.md](CANDIDATE_QUERY_PLANNING.md).

## Görev 07 — TF-IDF lexical baseline

`src/careermatch/matching/` eğitim-only TF-IDF sözlüğü, ortak teknik tokenizer,
sparse ilan index'i, kosinüs sıralaması, kontrollü lexical açıklamalar ve JSON
artifact doğrulamasını ayırır. CandidateProfile metni ile CanonicalJob başlık/açıklaması
kullanılır; beceri veya semantik skor üretilmez. Eğitim corpus'u ile test
fixture'ları ayrıdır. `scripts/evaluate_tfidf.py` retrieval metriklerini çevrimdışı
raporlar. `baseline` extra ve CI kurulumu hafif scikit-learn bağımlılıklarını sağlar.
Artifact ve raporlar Git dışında kalır; mevcut lisans korumaları korunur.
Ayrıntılar: [TFIDF_BASELINE.md](TFIDF_BASELINE.md).

## Görev 08 — Yerel çok dilli semantik retrieval

`matching/embeddings/` incelenmiş multilingual E5 Small revision'ını yalnızca
açık acquisition komutuyla edinir; inference yerel safetensors ve CPU ile yürür.
E5 query/passage prefix'leri, gerçek tokenizer ile bounded chunking, normalize
chunk mean, reusable dense ilan index'i ve bellekte ilan-only LRU ayrıdır.
SemanticMatch ham kosinüsü ve affine normalized skoru ayrı tutar; beceri veya
yeterlilik iddiası üretmez. Mevcut evaluation hattı ortak sonuç protokolüne
genişletildi; Task 07 fixture ve metrikleri korunarak gerçek model karşılaştırıldı.
Zorunlu testler fake backend ile offline; gerçek smoke ve kalite CLI'leri açıktır.
Standart CI model indirmez; elle başlatılan ayrı workflow gerçek doğrulama içindir.
Ayrıntılar: [SEMANTIC_EMBEDDINGS.md](SEMANTIC_EMBEDDINGS.md),
[EMBEDDING_MODEL_REVIEW.md](EMBEDDING_MODEL_REVIEW.md),
[MODEL_COMPARISON.md](MODEL_COMPARISON.md).


## Görev 09 — Hibrit sıralama ve beceri açıkları

`matching.hybrid.HybridRanker` Task 07 ve 08 indekslerini tek bir ilan havuzu için hazırlar. İlan gereksinimleri ve katalog rolleri indekste yeniden kullanılır. Task 06 tercihleri aday kanıtını ve arama filtrelerini sağlar. Her sorguda iki tam sıralama sabit ilan kimliğiyle hizalanır. RRF, beceri, genel deneyim ve rol tercihi ayrı bileşenler olarak hesaplanır. Her bileşenin yokluğu, etkin ağırlığı ve bilgi kapsamı sonuçta korunur.

`HybridMatch` aday metni veya vektörü içermez. Puanlanabilen sonuçların `to_ranked_job()` dönüşümü eski sözleşmeyi kullanır. Uygulama örneği ve kaynak sınırları [hibrit sıralama belgesinde](HYBRID_RANKING.md), deneylerin yeniden üretimi [değerlendirme raporunda](HYBRID_EVALUATION.md) bulunur.

## Görev 10 — Şirket ilan panoları

`providers` modülü, sürümlü pano kataloğunu ve alım ile yerel işleme izinlerini denetler. Lever ve Greenhouse adaptörleri aynı sınırlı HTTP istemcisini ve hata modelini kullanır. Ortak keşif servisi ilanları `CanonicalJob` olarak birleştirip tekrarları ayıklar. Task 06'nın yerel kısıtları bilinen ilan alanlarına uygulanır. Rol ve anahtar kelime sinyalleri yerel eşleştirmede kullanılabilir. Sağlayıcılara yalnızca pano kimliği ve belgelenmiş API parametreleri gönderilir.

Mevcut hibrit sıralayıcı için uyumluluk sentetik PDF/DOCX entegrasyonu ile doğrulandı. Gerçek ilanların alım ve işleme izinleri beklediğinden başlangıç kataloğu kapalı. Mimari ve izin ayrıntıları [sağlayıcı kılavuzunda](PUBLIC_JOB_PROVIDERS.md) ve [API incelemesinde](PUBLIC_JOB_API_REVIEW.md) yer alır.

## Görev 11 — Jobicy canlı ilan keşfi

`fetch_jobicy` çok işverenli akış sorgularını mevcut HTTP istemcisiyle yürütür. Süreç çapında paylaşılan aralık, akış, taksonomi ve durum sorgularını kapsar. `FeedListing` mevcut `CanonicalJob`’u sağlayıcı metadata ve sorgu kökeniyle taşır. Geçici keşif sonucu kesin coğrafya ve çalışma kurallarını uygular ve durumu doğrulanmış aktif havuzu ayrıca sunar. Mevcut hibrit katman bu havuzu yerelde sıralar. [Jobicy entegrasyonu](JOBICY_INTEGRATION.md)

## Görev 12 — Yerel ilan deposu

`storage.Database` kısa SQLite işlemleri ve sıralı göçleri yönetir. `JobRepository` izinli keşif kayıtlarını doğrular. `SyncCoordinator`, aynı veritabanındaki çağrıları koordine eder ve Task 11’in ağ bütçesini paylaşır. Kesin aktif havuz sağlayıcının durum zamanını kullanır. `SQLiteJobCache`, `SemanticEncoder` üzerinden hibrit indekse yalnızca ilan vektörlerini sağlar. [Şema ve akış](JOB_STORAGE.md) · [Önbellek](EMBEDDING_CACHE.md)

## Task 13

`CandidateService` oturuma ait profili çıkarır. `RecommendationService` planı, isteğe bağlı eşitlemeyi, SQLite anlık okumasını ve `HybridRanker` çağrısını birleştirir. Her süreçte paylaşılan `ModelResources` bir TF-IDF ve bir E5 örneği kullanır. Çıkarım süresince SQLite işlemi açık tutulmaz. [Servis arayüzleri ve yaşam döngüsü](RECOMMENDATION_SERVICE.md)

## Task 15 evaluation path

The offline evaluation package runs the versioned rankers over one judged pool and binds the selected configuration to its source, data and runtime hashes. Service integration is described in [Model quality improvements](MODEL_QUALITY_IMPROVEMENTS.md).

## Task 17-H bounded job interpretation cache

`ModelResources` owns a bounded, thread-safe, process-local LRU `JobInterpretationCache` (`1024` entries, `8 MiB` serialized payload ceiling) storing immutable job-only interpretations (`JobRequirements`, `RoleEvidence`, `SeniorityEvidence`) keyed by a deterministic SHA-256 content/version/taxonomy/catalog identity. Candidate state, ranking policy, explanation language, and live availability remain uncached and are evaluated per request inside the single ranking worker. See [RW07 interpretation cache validation](REAL_WORLD_JOB_INTERPRETATION_CACHE_VALIDATION.md).
