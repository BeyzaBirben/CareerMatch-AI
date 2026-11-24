# Görev 08 — Çok dilli semantik retrieval

Tarih: 24 Kasım 2026. Dal: feature/semantic-embeddings.
Gerçek pretrained E5 Small ile yerel CPU çıkarımı, token-aware chunking,
tekrar kullanılabilir ilan index'i ve adil baseline karşılaştırması uygulanmıştır.
Model bize ait bir eğitim çalışması değildir; ağırlıklar frozen zero-shot kullanılır.

## Model ve mimari

Seçilen model intfloat/multilingual-e5-small, revision
`614241f622f53c4eeff9890bdc4f31cfecc418b3`.
384 boyut, 12 katman, 512 token, kartta MIT beyanı ve safetensors desteği doğrulandı.
Kaynaklar, alternatiflerin gerekçesi ve dosya/hash ayrıntıları:
[EMBEDDING_MODEL_REVIEW.md](EMBEDDING_MODEL_REVIEW.md).

| Modül | Sorumluluk |
|---|---|
| config.py, models.py, exceptions.py | Doğrulanmış sınırlar, sonuçlar ve güvenli hatalar |
| acquisition.py | Yalnızca onaylı immutable revision'ı açık komutla edinme |
| model_loader.py | Doğrulanmış yerel safetensors, CPU/CUDA ve inference mode |
| backend.py | Testlerde ağır bağımlılık gerektirmeyen backend/tokenizer protokolü |
| preprocessing.py, chunking.py | Temsil azaltma, E5 prefix'leri ve gerçek tokenizer sınırları |
| encoder.py | Batch çıkarım, L2 doğrulama ve normalize mean pooling |
| cache.py | Sadece ilanlar için bounded/thread-safe LRU |
| ranking.py | Dense index, ham kosinüs, Top-K ve sözleşme uyumu |
| evaluation.py | Mevcut benchmark/meterikleri yeniden kullanma ve rapor doğrulama |
| validation.py | Açık gerçek-model smoke testi ve ölçülmüş benchmark |

Public import noktası careermatch.matching.embeddings paketidir.
Normal matching/embeddings import'u Torch veya Sentence Transformers import etmez,
model indirmez veya yüklemez. SemanticEncoder oluşturulması yükleme adımıdır;
sonraki encoding/ranking çağrıları aynı backend'i kullanır.

## Kurulum, edinme ve güvenli yükleme

Windows CPU kurulumu gerçekten şu sırayla çalıştırıldı:

```powershell
.\.venv\Scripts\python.exe -m pip install "torch>=2.6,<3" --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -e ".[dev,baseline,embeddings]"
.\.venv\Scripts\python.exe scripts/download_embedding_model.py
```

baseline ve ml extra'ları korundu. embeddings extra doğrudan ihtiyaç duyulan
NumPy, Torch, Sentence Transformers, Transformers, Hub, safetensors ve
SentencePiece bağımlılıklarını belirtir. Kurulan sürümler:

| Paket | Sürüm |
|---|---|
| Python | 3.11.9 |
| Torch | 2.15.0+cpu |
| Sentence Transformers | 5.7.0 |
| Transformers | 4.57.6 |
| huggingface-hub | 0.36.2 |
| safetensors | 0.8.0 |
| SentencePiece | 0.2.3 |
| NumPy / SciPy / scikit-learn | 2.4.6 / 1.17.1 / 1.9.1 |

Diğer paketler topluca yükseltilmedi. Gereken CPU Torch bağımlılıkları kuruldu.
GPU/CUDA paketi veya alternatif embedding modeli indirilmedi.

Model dosyaları artifacts/embeddings/models/<revision> altındadır ve Git dışında kalır.
Edinme ayrı ve açık bir komuttur; kullanıcı inference'ı sırasında yapılmaz.
Dosya boyutları/hashes ve architecture/pooling/modül listesi doğrulanır.
Doğrulanmış kurulum yeniden kullanılır; bozuk kurulum sessizce değiştirilmez.
Yarım dosyalar .partial alanında kalır; tamamlanmadan geçerli revision olmaz.

LocalE5Backend local_files_only=True, trust_remote_code=False ve
use_safetensors=True kullanır. Model yolları yalnızca uygulamanın onaylı
revision dizinine çözülebilir; kullanıcıdan rastgele model yolu kabul edilmez.
Remote auto_map ve beklenmeyen modül/dosyalar reddedilir.
Sentence Transformers sürümüne göre tokenizer/processor kwargs arayüzü uyarlanır;
ağ ve remote code kısıtları her iki yolda da korunur.

Varsayılan CPU'dur. Açık CUDA isteğinde erişilebilirlik kontrol edilir;
başka cihaza sessiz geçilmez. Model eval moduna alınır, gradient kapatılır ve
torch.inference_mode altında encode edilir. CPU thread sayısı varsayılan 4'tür;
bu ayar süreçteki Torch thread havuzunu etkiler. Gerçek CUDA çalıştırması yapılmadı.
Boyut, fast tokenizer ve etkin sequence sınırı çalışma zamanında doğrulanır.
Eksik/bozuk model için güvenli hata döner; random veya TF-IDF fallback'i yoktur.

## Temsil, prefix ve ön işleme

Birincil aday temsili yalnızca CandidateProfile.clean_text veya verilen metindir.
Task 06 sorgusu, onaylı/tespit edilmiş beceriler, kıdem veya roller eklenmez.
İlan temsili Task 07 ile aynı alanlardır: title + boşluk + description.
Açıklama eksikse gerçek başlık kullanılır; TITLE_ONLY_JOB uyarısı korunur.
CanonicalJob metadatası değiştirilmez.

Her aday parçasına query: , her ilan parçasına passage: eklenir; Türkçe için de aynıdır.
Başta zaten bulunan tekrar query/passage prefix'leri önce kaldırılır.
Sentence Transformers encode(prompt="", prompt_name=None) ile otomatik prompt
eklemez; tek prefix mekanizması uygulamanın hazırladığı metindir.
Testler backend'e gerçekten geçen metni doğrular.

NFC, satır/boşluk sadeleştirmesi ve kontrol karakteri temizliği uygulanır.
E-posta, HTTP(S) URL ve telefon benzeri diziler eşleştirme temsilinden çıkarılır.
Türkçe karakterler, büyük/küçük harf, teknik noktalama ve satır/bölüm yapısı korunur.
Stemming, stopword silme, çeviri veya genel lowercase yoktur.
C++, C#, .NET ve Node.js metin içinde korunur; Transformer kendi tokenizer'ını kullanır.
TF-IDF TechnicalTokenizer burada kullanılmaz; yalnızca ortak contact regex'i paylaşılır.
Bu filtreleme tam anonimleştirme değildir; ad/adres gibi bütün kişisel verileri tanımaz.
Özgün CandidateProfile.clean_text değiştirilmez.

## Yapılandırma ve token-aware chunking

| Ayar | Varsayılan |
|---|---:|
| Batch | 16 |
| Boyut / model sequence sınırı | 384 / 512 |
| Hedef content token sayısı | 384 |
| Overlap | 32 |
| Belge başına en çok pencere | 64 |
| İşlem başına toplam parça | 10000 |
| İlan sayısı | 5000 |
| Belge karakter sınırı | 100000 |
| İlan grubunun toplam karakter sınırı | 10000000 |
| İlan cache kapasitesi | 2000 |
| CPU thread | 4 |

Negatif/geçersiz sayılar, bool/int karışıklıkları, boyut değişikliği, desteklenmeyen
device ve çelişen limitler reddedilir. Başka bir revision ile cache uyuşmazlığını
ifade etmek mümkün olsa da gerçek yükleyici yalnızca incelenmiş revision'ı kabul eder.
Ayarlar mevcut değerlendirme etiketlerine göre optimize edilmemiştir.

Parçalama gerçek model tokenizer'ının offset_mapping ve input_ids bilgilerini kullanır.
Prefix ve special-token overhead'i ayrıca gerçek tokenizer ile sayılır.
384 content token hedefi modelin 512 sınırı değildir.
Uygun yerde paragraf/sentence sonu tercih edilir; uzun paragraflar token aralığıyla bölünür.
Overlap, ilerlemeyi durdurmayacak şekilde sınırlandırılır.

Her son prefix+parça metni tekrar tokenize edilerek sequence sınırı kontrol edilir;
gerekirse pencere daraltılır. İçerik sonuna kadar ilerlenir.
Aynı tam parça metni tekrar encode edilmez. Belge/pencere/toplam kaynak sınırı aşılırsa
hata döner; geriye kalan içerik sessizce atılmaz. Boş/kullanışsız girdi güvenli hatadır.
Tam parça metinleri public sonuç veya loglara konmaz.

## Embedding ve pooling

Backend partileri sırasını korur; batch_size kadar girdiyle çağrılır.
Çıktı shape=(parça sayısı,384), float ve finite olmalıdır.
Her parça vektörü L2 normalize edilir. Belgenin parçaları aritmetik ortalanır,
sonuç tekrar L2 normalize edilerek float32 tek belge vektörü elde edilir.
Tek parçada da aynı kural uygulanır. Zero norm, NaN/inf, yanlış shape veya
birbirini götüren ortalama güvenli hatadır; rastgele sonuç üretilmez.

Overlap ve mean pooling nadir ama önemli sinyalleri seyreltebilir; uzunluk veya
section ağırlığı bu sürümde yoktur. Max-chunk seçimi veya farklı pooling
benchmark skorunu yükseltmek amacıyla eklenmedi.

EncodedDocument, hesaplama API'sinin vektör/chunk_count nesnesidir; vektör repr'de
gizlidir. Bu nesne public ranking JSON'u veya kalıcı saklama modeli değildir.
SemanticMatch hiçbir aday vektörü, UUID, CV metni veya chunk metni içermez.

## Index, cache ve sıralama

build_semantic_job_index, CanonicalJob tuple'ını, read-only float32 ilan matrisi,
model/config kimliği, revision ve chunk sayılarını saklar. Aynı index farklı adaylar
için yeniden kullanılır. Başka model/revision/config, yanlış shape veya kaynak
sınırıyla uyumsuz index reddedilir. Yinelenen job.identity kabul edilmez.

İlan önbelleği bellekte, bounded LRU ve RLock ile korunur. Anahtar SHA-256 içinde
job.identity, normalize eşleştirme metninin fingerprint'i, model/config kimliği ve
passage türü yer alır. Kimlik tüm ayarları, revision, preprocessing, pooling,
boyut, backend kökeni ve gerçek backend'de dependency sürümlerini içerir.
Uyumluluk muhafazakârdır; batch/limit gibi değişiklikler de miss oluşturabilir.

Eşleştirme metni değişirse eski vektör yanlış kullanılmaz. Salt çıkarılmış contact
alanındaki değişiklik aynı normalize metni bırakırsa vektörün kullanımı geçerlidir.
Cache hit/miss/eviction ölçülebilir; bozuk/uyumsuz entry atılır.
Aday encode çağrıları bu cache'e hiç başvurmaz. Aday kimliğinden key üretilmez.
İlan embedding'leri için disk cache veya index persistence uygulanmadı;
Task 12'nin kalıcı saklama işi başlatılmadı.

Ham semantic kosinüs -1..1 aralığında korunur. L2 vektörlerin dot product'ı
float64 skor hesabıyla kullanılır; küçük float32 sapmalarında 1e-5 toleransla kırpılır.
Sıralama azalan ham skor, eşitlikte kalıcı job.identity sırasıdır.
Top-K varsayılan 10, strict pozitif int ve max_jobs içinde olmalıdır.
Boş ilan listesi boş sonuçtur; başarısız aday encode'u yüksek skorla örtülmez.

SemanticMatch raw_cosine_similarity ve normalized_semantic_score alanlarını ayrı tutar:
normalized=(raw+1)/2. Bu dönüşüm monotonic'tir, olasılık veya yöntemler arası
kalibrasyon değildir. 0.85 ham skor %85 uygunluk anlamına gelmez.
SEMANTIC_MATCH_ONLY ile yöntem açıkça etiketlenir. Açıklama olarak beceri/yeterlilik
iddiası üretilmez; title-only/snippet/gerçek chunking kalite uyarıları verilir.

to_ranked_job final_score ve semantic_score'u aynı normalized değere koyar.
skill_score, experience_score ve role_score None; matched/missing beceriler boş kalır.
URL, live/cached/demo/dataset, konum ve bilinmeyen tarihler korunur.

## Kullanım

```python
from careermatch.matching.embeddings import (
    SemanticEncoder,
    build_semantic_job_index,
    rank_semantic_job_index,
)
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.schemas import CandidateProfile

encoder = SemanticEncoder()
_, cases, _ = load_evaluation_fixtures()
index = build_semantic_job_index(encoder, cases[0].canonical_jobs())
candidate = CandidateProfile(
    source_file_type="pdf",
    clean_text="Python FastAPI PostgreSQL backend services",
)
results = rank_semantic_job_index(encoder, candidate, index, top_k=3)
ranked = results[0].to_ranked_job()
```

Bu örnek yerelde önceden edinilmiş modeli kullanır; fixture'lar sentetiktir.
Normal uygulama inference'ı sırasında acquisition çağrılmamalıdır.

## Gerçek smoke testi ve performans

```powershell
.\.venv\Scripts\python.exe scripts/smoke_embedding_model.py
.\.venv\Scripts\python.exe scripts/smoke_embedding_model.py --benchmark-jobs 1000 --repeats 10 --output data/processed/embedding_evaluation/smoke_1000.json
```

Smoke testi socket bağlantıları engellenerek gerçek modeli yükledi.
EN/TR encode, finite 384 boyutlu L2 sonuç, 1e-5 toleransta tekrar üretilebilirlik
ve üç parçalı uzun belge doğrulandı. Maksimum tekrar farkı 0.0 bulundu.
İlgili sentetik iş, ilgisiz işten yüksek sıralandı. Bu sonuç gerçek modelle ölçüldü;
zorunlu sahte backend testleri bu kalite bulgularının yerine geçirilmedi.

Ortam: Windows, Intel64 Family 6 Model 154 Stepping 3, Python 3.11.9,
CPU/4 thread, batch=16, yukarıda kayıtlı dependency sürümleri.
Dört sabit sentetik backend/frontend/data/cloud şablonundan ilanlar üretildi.
Her aday ve ilan bu benchmark'ta bir parçadır. Top-K=10, iki ısınma turu vardır.

| İşlem | 100 ilan / 5 tekrar | 1000 ilan / 10 tekrar |
|---|---:|---:|
| Model yükleme ve bütünlük kontrolü | 8460.987 ms | 8851.671 ms |
| Aday embedding'i | 20.429 ms | 23.752 ms |
| Bütün ilan embedding'leri | 882.024 ms | 7023.079 ms |
| Cache sonrası index birleştirme | 20.706 ms | 188.410 ms |
| İlk prepared-index sıralaması | 22.394 ms | 26.716 ms |
| Tekrarlı query medyan | 37.662 ms | 28.086 ms |
| Tekrarlı query p95 | 52.008 ms | 29.494 ms |
| Süreç peak working set | 842276864 bayt | 843427840 bayt |

p95 nearest-rank ile hesaplandı. Query ölçümü yeniden aday encode, dot product,
sıralama ve sonuç modelini içerir; model yükleme/ilan çıkarımı hariçtir.
Index birleştirme daha önce hesaplanan ilan cache'ini kullanır; soğuk end-to-end
ilan index maliyeti embedding ve birleştirme maliyetlerinin toplamını içerir.
1000 ilan için 1000 parça, 1000 hit; smoke'taki iki iş dahil 1002 miss/entry ölçüldü.
Aday vektörü cache'lenmez.

Peak working set Windows process ölçümüdür; süreçteki model/kütüphane belleğini de içerir.
100-ilan/1000-ilan süre farkları runtime/cache/ölçüm değişkenliği gösterebilir;
küçük tekrar sayısından doğrusal ölçek veya başka yöntemden hız üstünlüğü çıkarılmaz.
Bunlar donanımdan bağımsız garanti veya gerçek corpus kalite ölçümü değildir.

## Değerlendirme ve test ayrımı

Gerçek kalite karşılaştırması:
[MODEL_COMPARISON.md](MODEL_COMPARISON.md).
TF-IDF 0.733333 MRR ve 0.777522 NDCG@3 olarak yeniden üretildi.
Gerçek E5 MRR=0.850000, NDCG@3=0.863093; Precision@3=.533333 ve Recall@3=.900000
iki yöntemde eşittir. Dil grupları ve iyileşmeyen örnekler karşılaştırma belgesindedir.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pip check
```

Son tam çalıştırma: **796 passed in 32.71s**; önceki 667 ve 129 yeni test.
Ruff All checks passed; pip check No broken requirements found.
Ayrıca Torch, Sentence Transformers, Transformers, Hub, safetensors ve SentencePiece
import'ları engellenerek 129 zorunlu yeni test **10.06 s** içinde geçti.

Zorunlu unit/integration testleri deterministik fake backend kullanır:
config/strict tipler, prefix'in gerçek backend girdisi, preprocessing,
token/overlap/overhead/content/limit, pooling, batch sıra, bozuk vektörler,
negatif/ortogonal/opposite skor, Top-K/tie, model uyumsuzluğu, cache invalidation/LRU,
yerel model güvenliği, edinme kesintisi ve uyumsuz karşılaştırmalar sınanır.
EN/TR PDF/DOCX parse → profile → skill enrichment → mocked semantic → RankedJob
akışı ve gizlilik doğrulandı. Sahte report fixture'ları yalnızca karşılaştırıcı
yazılımının davranış testidir; gerçek model değerlendirmesi olarak dışa aktarılmaz.
Fake encoder ile gerçek kalite raporu üretme girişimi reddedilir.

Standart CI yalnızca dev,baseline kurar; HF/Transformers offline çevre değişkenleri
ayarlanır ve model indirmez. Ayrı embedding-validation workflow'u yalnızca
workflow_dispatch ile açılır; CPU kurulumu, acquisition, smoke ve gerçek karşılaştırma
adımlarını içerir. GitHub workflow'ları bu oturumda uzaktan çalıştırılmadı.

## Gizlilik, sınırlar ve Task 09

Tüm CV inference'ı yereldir. Kullanıcı metni, CV dosyası veya vektörü hiçbir
servise gönderilmez; loglanmaz ve diske yazılmaz. Public model ağırlığı indirme
adımı CV inference'ından ayrıdır. Telemetri kapatılır, inference yüklemesi offline'dır.
Aday UUID'si ve vektörleri ranking JSON'unda yoktur. Kalıcı dosyalar yalnızca
model kurulumu ve sayısal/sentetik değerlendirme raporlarıdır; Git dışında kalır.
Anonim model/vektör upload'ları veya keyfi model yolları desteklenmez.

E5 benzerliği gereksinimlerin sağlandığını kanıtlamaz. Mean pooling nadir becerileri
seyreltebilir; chunk overlap etkisi, genel benzerlik ve yüksek skor aralığı vardır.
Sentetik benchmark küçük ve daha önce görülmüştür; cross-language sonuçları yalnız
birer vakaya dayanır. Negation/skill/experience evidence bu yöntemde değerlendirilmez.
Task 09 ham lexical/semantic skorları ayrı almalı; uygun geliştirme verisiyle
kalibrasyon, beceri ve deneyim kanıtlarını ele almalıdır. Hybrid ağırlık, canlı API,
UI veya Task 12 saklama katmanı bu görevde uygulanmadı. Task 09 başlatılmadı.

Son dosya kontrolünde değişen/yeni 29 Python dosyası AST ile parse edildi ve
0 yorum token'ı bulundu. 37 dosyada boşluk/satır sonu hatası yoktu.
İki Task 07 fixture hash'i, model/rapor Git dışlamaları, standart CI offline
ayarı ve gerçek-model workflow'unun yalnızca manuel olması doğrulandı.
main referansı 4fe4ee19bcce1cbb047c11a5b815efb64922cbf5 olarak kaldı.
