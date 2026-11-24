# Görev 07 — TF-IDF baseline eşleştirme

Tarih: 24 Kasım 2026. Dal: `feature/tfidf-baseline`.
Bu katman CV ve ilanlar arasında yeniden üretilebilir sözcüksel benzerlik hesaplar.
Eğitilmiş bir işe alım olasılığı modeli değildir. Sentence Transformers, embedding,
hybrid skor, sağlayıcı HTTP kodu veya UI bağlantısı eklenmemiştir.

## TF-IDF ve kosinüs

TF-IDF, belge içindeki terim sıklığını eğitim kümesindeki ters belge sıklığıyla
ağırlıklandırır. Çok yaygın terimler genellikle daha az ayırt edicidir; kelime ve
ikili kelime özellikleri sözcüksel örtüşmeyi temsil eder.
Varsayılan sublinear TF, sıfırdan büyük frekans için 1 + log(tf) kullanır.
Smooth IDF scikit-learn politikasındadır: log((1 + n)/(1 + df)) + 1.
Her belge L2 normalize edilir.

Kosinüs iki vektörün yön benzerliğidir. Negatif olmayan TF-IDF için skor 0–1'dir.
0, gözlenen ortak sözlük özelliği bulunmadığını belirtir; kişinin yetersiz
olduğunu göstermez. Skorlar olasılık, doğrulanmış beceri veya semantik anlama değildir.
±1e-10 yuvarlama toleransı dışındaki değerler reddedilir; küçük sapmalar 0–1'e kırpılır.
NaN ve sonsuz skorlar kabul edilmez.

## Mimari ve public API

| Modül | Sorumluluk |
|---|---|
| `matching/models.py` | Donmuş Pydantic config, limit, metadata ve BaselineMatch |
| `matching/preprocessing.py` | NFC, boşluk/casing ve teknik tokenizer |
| `matching/corpus.py` | Açıkça onaylanmış eğitim corpus'u ve kaynak sınırları |
| `matching/tfidf_baseline.py` | Fit, transform, salt okunur sözlük/IDF görünümü |
| `matching/ranking.py` | Tekrarlanabilir sparse ilan indeksi, sıralama ve açıklama |
| `matching/persistence.py` | Trusted path altında doğrulanan JSON model durumu |
| `matching/metrics.py` | Precision@K, Recall@K, MRR ve graded NDCG@K |
| `matching/evaluation.py` | Ayrı sentetik fixture'lar ve ortak değerlendirme hattı |
| `matching/exceptions.py` | Ham girdi içermeyen sabit hata kodları |
| `scripts/evaluate_tfidf.py` | Çevrimdışı değerlendirme CLI giriş noktası |

Public import noktası `careermatch.matching` paketidir.
TfidfBaseline.fit yalnızca TrainingCorpus kabul eder.
transform, rank_jobs ve rank_job_index eğitim yapmaz.
build_job_index, sabit ilan kümesinin vektörlerini tekrar kullanmayı sağlar.
Model ve index bellek içindedir; fit veya rank kendiliğinden dosya yazmaz.

## Yapılandırma ve kaynak sınırları

| Ayar | Varsayılan |
|---|---|
| ngram_range | (1, 2); 1–3 arası sıralı iki sınır |
| min_df | 1; strict pozitif int veya (0, 1] float |
| max_df | 1.0; strict pozitif int veya (0, 1] float |
| max_features | 20.000; en çok 100.000 |
| sublinear_tf | True |
| norm / dtype / smooth_idf | l2 / float64 / True |
| casing | unicode; alternatif turkish |
| Eğitim belgesi sayısı | En çok 10.000 |
| İlan sayısı | En çok 5.000 |
| Her metin | En çok 100.000 karakter |
| Bir corpus/transform grubunun toplam metni | En çok 10.000.000 karakter |
| Açıklama terimi | En çok 5; yapılandırılabilir 0–10 |
| Model JSON dosyası | En çok 20 MiB |

MatchingLimits sınırları daha düşük veya modelde belirtilen üst sınırlara kadar
daha yüksek seçilebilir. Büyük corpus'larda min_df/max_df ve max_features yalnızca
ayrılmış geliştirme verisiyle belirlenmelidir. Sentetik deney varsayılanları
değiştirmemiştir. Boş corpus, boş sözlük, çelişen df sınırları ve bozuk model
durumu güvenli hata üretir. Sayı yerine bool verilmesi kabul edilmez.

## Ön işleme, Türkçe ve teknik terimler

Aynı TechnicalTokenizer fit ve inference sırasında kullanılır.
Metin NFC'ye çevrilir; gereksiz boşluklar sadeleşir ve kontrol karakterleri çıkarılır.
E-posta, HTTP(S) URL ve telefon benzeri sayı dizileri tokenizasyondan önce atılır.
Bu işlem kapsamlı bir kişisel veri temizleyici değildir; ad ve adres tanıma iddiası yoktur.
Kaynak metin değiştirilmez, normalize edilmiş görünüm geçici kullanılır.

Unicode politikası casefold kullanır, İ sonrası oluşan birleşen noktayı temizler:
I → i, İ → i, ı → ı, i → i. Türkçe karakterler korunur.
Açık casing="turkish" politikasında I → ı, İ → i olur:
IŞIK → ışık ve İŞ → iş. Global Türkçe casing, İngilizce büyük/küçük harfli
API/api gibi teknik yazımlarda farklı sonuç verebilir. Varsayılan unicode
politikası ve bu ayrım test edilmiştir; otomatik dil tespiti yapılmaz.

Scikit-learn'ün varsayılan tokenizer'ı C++, C#, .NET ve Node.js ayrımlarını kaybeder.
Özel tokenizer şu özellikleri korur:

| Girdi | Token |
|---|---|
| C, C++, C# | c, c++, c#; ayrı özellikler |
| .NET, ASP.NET | .net, asp.net |
| Node.js, React.js | node.js, react.js |
| Java, JavaScript | java, javascript; ayrı |
| React, React Native | react, react_native; ayrı |
| Scikit-learn | scikit-learn |
| PostgreSQL, FastAPI | postgresql, fastapi |

Sayıdan ibaret veya 80 karakterden uzun token'lar alınmaz.
Teknik noktalama genel olarak silinmez. React Native atomik tutulur;
React.js/React gibi alias'lar otomatik eşdeğer sayılmaz.
Stemming, stopword listesi, çeviri, semantik çıkarım veya beceri ağırlığı yoktur.
Tekrarlanan terimler TF'ye katkı verir, sublinear TF etkilerini sınırlar.

## Eğitim sınırı ve veri sızıntısını önleme

TrainingCorpus alanları corpus_id, source, split, approved ve documents'tır.
split yalnızca train olabilir. approved gerçekten True olmalıdır.
source synthetic veya approved_local'dır; bu alan hukuki lisans incelemesinin
yerine geçmez. Uygulama yalnızca izinli, kişisel veri içermeyen eğitim içeriğini
bu arayüze vermelidir; yüklenen CV'leri eğitim corpus'una çevirmemelidir.

Eğitim belgeleri modelin sözlüğünü ve IDF'sini belirler. Model bir kez fit edilir;
ikinci fit ALREADY_FITTED hatasıdır. Yeni eğitim için ayrı TfidfBaseline oluşturulur.
CV, validation/test metni veya canlı ilanlar yalnızca transform edilir.
Bilinmeyen sözcükler sıfır özellik üretir; gizli refit fallback'i yoktur.
Sözlük ve kopyalanmış IDF, dışarıdan değiştirilerek eğitim durumu güncellenemez.

Eğitim ve test fixture'ları ayrı JSON dosyalarıdır. Test yargıları hiçbir zaman fit'e
verilmez. Loader tam metin tekrarlarını ve hatalı split/yargı/kimlikleri kontrol eder.
Bu, yakın anlamlı veya benzer içeriklerin bağımsızlığını kanıtlayan bir denetim değildir.
Gerçek deneyde veri bölünmesi fit'ten önce, yazar/şirket/şablon sızıntıları da gözetilerek yapılmalıdır.

Corpus metadata'sında kaynak etiketi, belge ve boş olmayan belge sayısı ile normalize
metinlerin sıralı SHA-256 fingerprint'i bulunur. Ham eğitim belgeleri artifact'a yazılmaz.
Lisans/kökeni çözülmeyen `nonameee12233/job-resume-matching` indirilmedi veya kullanılmadı.
Task 02 indirme/lisans korumaları değiştirilmedi. Alternatif gerçek corpus bu görevde alınmadı.

## Aday ve ilan temsili

Birincil baseline aday için yalnızca CandidateProfile.clean_text veya verilen metni
kullanır. confirmed/detected beceriler, rol tercihleri ve deneyim eklenmez.
Task 05 zenginleştirmesi birlikte kullanılabilir ancak baseline ağırlığını değiştirmez.

İlan temsili `job.title + " " + job.description` biçimindedir.
required_skills/preferred_skills skora ayrıca katılmaz; alanları tekrar ederek
gizli ağırlıklandırma yapılmaz. Açıklama yoksa başlıkla eşleştirme yapılır ve
TITLE_ONLY_JOB uyarısı döner. Snippet kalite bilgisi ayrıca uyarıyla korunur.
Açıklama üretilmez, boş metin veya OOV vektörler açık zero-vector uyarısı taşır.

## Sparse hesaplama, sıralama ve sonuçlar

Vektörler CSR sparse matrislerdir. Kosinüs dense_output=False ile hesaplanır.
Bütün belge-çiftleri matrisi oluşturulmaz; tek aday × N ilan benzerliği kullanılır.
Sıralama için yalnızca uzunluğu N olan sınırlı skor dizisi ayrılır.
JobIndex okuma amaçlı sparse diziler ve model kimliği taşır. Başka modelin index'i
reddedilir. Her CV isteğinde eğitim veya aynı index için tekrar ilan dönüşümü gerekmez.

İlanlar azalan ham kosinüsle sıralanır; eşitlikte job.identity alfabetik sıradır.
Yinelenen iş kimlikleri reddedilir. Top-K varsayılanı 10'dur; strict pozitif int
olmalı ve max_jobs'u aşmamalıdır. K kayıt sayısından büyükse mevcut kayıtlar döner.
Boş ilan listesi boş tuple döndürür. Rank 1'den başlar.

BaselineMatch, özgün CanonicalJob alanlarını, rank, cosine_similarity, model_id,
method=tfidf_word_v1, lexical_overlap, warnings ve sabit reason_codes içerir.
SourceState live/cached/demo/dataset, şirket/URL/konum ve bilinmeyen tarihler korunur.
Cached kayıt canlıya çevrilmez; posted_at üretilmez.

to_ranked_job, aynı işi ve skoru RankedJob.final_score'a taşır.
semantic_score, skill_score, experience_score ve role_score None kalır;
matched/missing/unknown_skills doldurulmaz. TFIDF_BASELINE_ONLY kaynağı açıktır.

## Sözcüksel açıklamalar ve gizlilik

Katkı, aday ve ilan TF-IDF vektörlerinin gerçek ortak özelliğinin çarpımıdır.
Yalnızca Task 05 taksonomisindeki kanonik beceri adlarının token gösterimine
tam uyan sözlük özellikleri gösterilir. Skor bu allowlist ile değiştirilmez.
Terimler azalan katkı, eşitlikte alfabetik sırayla sınırlı sayıda döner.
Bunlar doğrulanmış beceriler değil, lexical_overlap/contributing terms'tür.
CV cümlesi, iletişim bilgisi veya rastgele isim açıklama olarak gösterilmez.
Örtüşme yoksa açıklama uydurulmaz.

CandidateProfile veya profile_id sonuç modeline yerleştirilmez.
Kod CV metni, e-posta veya profilin hassas serialization context'ini loglamaz.
Aday vektörleri veya yüklenen CV'ler diske yazılmaz.
Sonuçlar özgün ilan metadatasını içerir; bu metadata'nın güvenilirliği gelecek
sağlayıcı adaptörünün sorumluluğudur. Bu katman bütün ilan verileri için PII temizleyicisi değildir.

## JSON artifact kalıcılığı

save_baseline varsayılan olarak `artifacts/tfidf/<model_id>.json` üretir.
Dosya Git dışında tutulur. Bellek içi kullanım kalıcılık gerektirmez.
Dosya zaten varsa yazılmaz. Boyut aşımı dosya oluşturmadan reddedilir.

Artifact config, limits, metadata, vocabulary ve IDF içerir.
Model kimliği bunların deterministik durum özetidir; dış envelope ayrıca SHA-256
taşır. Format/preprocessing sürümleri ve scikit-learn/NumPy/SciPy tam sürümleri
kontrol edilir. Sözlük boyutu, tekillik, IDF şekli/sonluluğu/aralığı ve corpus
sayıları tekrar doğrulanır. Eksik/bozuk dosya veya checksum hatası güvenli hata verir.

load_baseline yalnızca uygulamanın belirlediği trusted_root içindeki JSON yolunu kabul eder.
Anonim model upload'ları bu API'ye bağlanmamalıdır. Checksum kimlik doğrulama veya
dijital imza değildir; trusted path gereklidir. Pickle/joblib kullanılmaz ve modelden
kod çalıştırılmaz. Yeniden kurulumda sürüm değişirse yeni onaylı eğitimle model
üretmek gerekir; eski dosya sessizce uyarlanmaz veya refit edilmez.

## Kullanım

```python
from careermatch.matching import (
    TfidfBaseline,
    build_job_index,
    load_baseline,
    rank_job_index,
    save_baseline,
)
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.schemas import CandidateProfile

corpus, cases, _ = load_evaluation_fixtures()
baseline = TfidfBaseline().fit(corpus)
candidate = CandidateProfile(
    source_file_type="pdf",
    clean_text="Python FastAPI PostgreSQL backend services",
)
index = build_job_index(baseline, cases[0].canonical_jobs())
results = rank_job_index(baseline, candidate, index, top_k=3)
ranked_job = results[0].to_ranked_job()
```

Örnek fixture'lar yalnızca demo/değerlendirme içindir.
İzinli gelecekteki eğitim metinleri ayrı TrainingCorpus ile verilebilir;
dosya indiren veya dataset şemasına bağımlı bir training loader yoktur.
İsteğe bağlı `path = save_baseline(baseline)` ve
`restored = load_baseline(path)` çağrıları dosyanın varlığına göre açıkça yönetilmelidir.
Tekrarlı kaydetme ARTIFACT_EXISTS üretir.

## Sentetik değerlendirme yöntemi ve gerçek metrikler

`tests/fixtures/tfidf/training.json`: 24 sentetik eğitim belgesi.
`tests/fixtures/tfidf/evaluation.json`: 10 ayrı held-out aday/ilan senaryosu.
Her ilanın manuel 0–3 relevance yargısı vardır. Senaryolar güçlü/kısmi/ilgisiz
ilişkiler, EN/TR, dil çifti farkı, eksik açıklama, OOV, sıfır örtüşme ve birden
fazla ilgili ilanı kapsar. İlgili test metinleri eğitim belgelerinin tam kopyaları değildir.

Precision@K ve Recall@K için grade > 0 binary relevance'tır.
Precision paydası az sonuç dönse de K'dır. Recall paydası bütün ilgili işlerdir.
MRR tüm dönen sıralamadaki ilk ilgili sonucun ters sırasıdır; K ile kesilmez.
NDCG@K gain=2^grade−1 ve log2(rank+1) kullanır. İlgili ilan yoksa bütün metrikler 0'dır.
Genel metrics API'sinde yargısız sonuç 0 sayılır; fixture loader her ilan için
yargı gerektirir. Tekrarlanan sıralama kimlikleri veya geçersiz notlar reddedilir.
Sonuçlar aday başına macro ortalamadır.

24 Kasım 2026 çalıştırması, K=3:

| Dil çifti | Vaka | Precision@3 | Recall@3 | MRR | NDCG@3 |
|---|---:|---:|---:|---:|---:|
| EN → EN | 6 | 0.5000 | 0.8333 | 0.7500 | 0.7718 |
| TR → TR | 2 | 0.6667 | 1.0000 | 0.7500 | 0.8221 |
| EN → TR | 1 | 0.3333 | 1.0000 | 0.3333 | 0.5000 |
| TR → EN | 1 | 0.6667 | 1.0000 | 1.0000 | 1.0000 |
| Genel | 10 | 0.5333 | 0.9000 | 0.7333 | 0.7775 |

0 vaka dışlandı, 0 geçersiz vaka vardı. Bozuk fixture'lar atlanmaz, hata üretir.
İngilizce backend ve Türkçe veri analizi örneklerinde ilgili ilan ilk sıradadır.
Türkçe backend vakasında genel kelime örtüşmesi ilgisiz ilanı öne çıkarmıştır
(MRR=0.5). Yalnız farklı dillerdeki eş anlamlara dayanan EN→TR vakasında ilgili
ilanda skor 0'dır ve üçüncü sıraya düşer. Ortak Python/FastAPI terimleri olan
TR→EN örneği ilk sırayı bulur. OOV vakasında bütün skorlar 0 olup kimlik eşitlik
kuralı uygulanır; bu bir başarı iddiası değildir.

Metrikleri yükseltmek için bu küçük suite'e göre stopword/df ayarı yapılmadı.
Sentetik ve aynı geliştirici tarafından etiketlenmiş sonuçlar kör değerlendirme,
gerçek iş tavsiyesi kalitesi veya işe alınma başarısı ölçümü değildir.

Modelde 298 özellik vardır. Model kimliği:
`16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`.

## CLI, kurulum ve CI

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,baseline]"
.\.venv\Scripts\python.exe scripts/evaluate_tfidf.py --output data/processed/tfidf_evaluation/task07_report.json
```

İlk çalıştırmada varsayılan output report.json da kullanılabilir.
Çıktı dosyası mevcutsa üzerine yazılmaz; yeni dosya adı seçilmelidir.
Output yalnızca data/processed/tfidf_evaluation altında olabilir.
Rapor config/model kimliği, kaynak fingerprint'leri, sürümler, vaka sayıları,
kimlik/skor sıralamaları, uyarı kodları ve metrikleri içerir; CV/ilan metni içermez.
Import sırasında değerlendirme yapılmaz; ağ isteği yoktur.

baseline extra NumPy, SciPy ve scikit-learn içerir. Mevcut ml extra korunmuştur;
Task 07 için Sentence Transformers kurulması gerekmez. GitHub Actions kurulum
adımı .[dev,baseline] kullanır. Aynı editable kurulum bu ortamda başarıyla çalıştı.
GitHub Actions bu oturumda tetiklenmedi; uzak CI sonucu iddia edilmiyor.

## Performans ölçümü

Python 3.11.9, Windows, Intel64 Family 6 Model 154 Stepping 3;
NumPy 2.4.6, SciPy 1.17.1, scikit-learn 1.9.1. CPU kullanıldı.
24 eğitim belgesi, 298 özellik; dört sabit backend/frontend/data/cloud şablonundan
üretilen 1.000 sentetik CanonicalJob, Top-K=10.

| Ölçüm | Sonuç |
|---|---:|
| Eğitim | 30.073 ms |
| İlan index'i kurma | 70.244 ms |
| Tek aday, hazır index üzerinde medyan | 33.295 ms |
| Aynı işlem p95 | 53.108 ms |

time.perf_counter ile üç ısınma sonrası 25 tekrar ölçüldü.
p95 sıralanmış 25 örneğin 24'üncüsüdür. Index şekli (1000, 298), nnz=11.250.
Aday sorgusu Python/FastAPI/PostgreSQL/Docker backend terimlerinden oluşur.
Query süresi transform, sparse kosinüs, sıralama, taksonomi allowlist'i ve Top-10
açıklamalarını içerir; parse, ilk eğitim, index kurma veya ağ gecikmesini içermez.
Şablon tekrarları gerçek corpus çeşitliliği değildir. Ölçüm bu ortamın
gözlemidir; hız/kalite garantisi veya embedding sistemleriyle karşılaştırma değildir.
Detaylı gözlem data/processed/tfidf_evaluation/benchmark.json altında Git dışındadır.

## Testler ve doğrulama

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pip check
git diff --check
git status --short
```

Son tam test: 667 passed in 20.13s; önceki 537 test ve 130 yeni test.
Ruff: All checks passed. pip check: No broken requirements found.
CLI başarıyla çalıştırıldı ve yukarıdaki ölçülmüş raporu üretti.

Testler Unicode/teknik token'lar, eğitim-only sözlük/IDF, inference sırasında
fit yasağı, config/limitler, sparse/zero/OOV, sıralama/eşitlik/Top-K,
source state, RankedJob uyumu, JSON roundtrip/checksum/sürüm/boyut/trusted path,
metrik formülleri ve bozuk fixture'ları kapsar.
EN/TR PDF ve DOCX parsing → CandidateProfile → skill enrichment → TF-IDF →
sıralama → JSON model roundtrip entegrasyonu çevrimdışı doğrulandı.
Gerçek CV, unresolved dataset, API anahtarı veya model indirmesi kullanılmadı.

## Task 08–09 entegrasyonu ve kalan sınırlar

Task 08 aynı train/test ayrımını, CanonicalJob kimliklerini, birincil metin temsilini
ve retrieval_metrics/evaluate_cases değerlendirme hattını kullanmalıdır.
Yeni yöntem aynı relevance yargıları üzerinde ayrı yöntem kimliği ve raporla
ölçülmelidir; eğitim/test verileri karşılaştırma sırasında değiştirilmemelidir.
Task 09 lexical baseline'ı açık bir bileşen olarak kullanabilir;
TF-IDF örtüşmesinden doğrulanmış beceri veya deneyim skoru türetmemelidir.
Aday onayı ve sağlayıcı arama planı Task 06'da kalır; arama sorgusu CV temsilinin
yerine geçirilmemelidir.

TF-IDF eş anlam, çeviri, bağlam, olumsuzluk, farklı alias yazımları veya işe
uygunluk koşullarını anlamaz. Ortak genel kelimeler yanıltıcı olabilir.
Yeni sözlükteki teknoloji adları OOV olur. Gerçek, izinli ve ayrılmış veriyle
değerlendirme gereklidir. Semantik/karma sıralama ve UI bu görevde uygulanmadı.
Task 08 başlatılmadı; commit/push/merge işlemi yapılmadı.
