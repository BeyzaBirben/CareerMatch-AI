# CareerMatch AI

Türkçe ve İngilizce CV'leri iş ilanlarıyla açıklanabilir biçimde eşleştirmeyi
hedefleyen Python projesi.

## Mevcut durum

Task 14 ile iki dilli Streamlit arayüzünde CV analizini, beceri ve rol onayını, Jobicy önerilerini ve ilan bazında kanıtları inceleyebilirsiniz. Yerel E5 ile çevrimdışı demo da aynı iş akışını kullanır. [Arayüz, ölçümler ve kullanım kılavuzu](docs/STREAMLIT_UI.md)

Task 13 ile CV analizi ve onaylı tercihlerden öneri üretimi iki ayrı servis çağrısıdır. Varsayılan çağrı yerel ilanları sıralar. `python scripts/check_recommendations.py --demo` sentetik PDF ile bütün akışı çalıştırır. [Öneri servisi, gerçek sonuçlar ve entegrasyon](docs/RECOMMENDATION_SERVICE.md)

Task 12 ile Jobicy ilanları yerel SQLite deposunda saklanır. Hibrit sıralama aynı ilan ve model için doğrulanmış E5 vektörünü yeniden kullanabilir. Yeni senkronizasyon hedefi dört saat, geçiş başlangıçları arasındaki asgari süre bir saattir. Aktiflik son Jobicy onayından altı saat sonra dolar. Geçiş, bir sonraki hedefe kadar dolacak onayları ortak istek bütçesiyle varsayılan olarak en fazla üç adet 100 kimliklik pakette yeniler. Lever ve Greenhouse panolarının izinleri açık bekliyor. [İlan deposu](docs/JOB_STORAGE.md) · [Embedding önbelleği](docs/EMBEDDING_CACHE.md)

Başlangıç sayfası API anahtarı, veri seti ve model indirmesi gerektirmez.

## Kurulum

Python 3.11 kurulu olmalıdır. Depo kökünde Windows PowerShell ile:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,baseline,evaluation]"
Copy-Item .env.example .env
```

`.env` isteğe bağlıdır. Lever ve Greenhouse pano denetimi API anahtarı gerektirmez.
CI ve tam test paketi `evaluation` grubunu kullanır. Rapor entegrasyon testleri toplanırken Matplotlib yüklenir ve grafikler başsız `Agg` arka ucuyla üretilir.
Sanal ortamı etkinleştirmek zorunlu değildir; komutlar doğrudan ortamın Python'unu kullanır.

## Çalıştırma

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Tarayıcıda `http://localhost:8501` adresini açın. Durdurmak için terminalde
`Ctrl+C` kullanın.

## Doğrulama

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

CI, Python 3.11 üzerinde aynı kontrolleri API anahtarı ve model olmadan çalıştırır.
Streamlit AppTest iki dilde gezinmeyi, CV yüklemeyi, sonuçları ve aday oturumlarını denetler.

## Paketler

Temel kurulum Streamlit, Pydantic, pydantic-settings, httpx, PyMuPDF,
python-docx ve lxml içerir. Geliştirme araçları `dev` grubundadır.
`pdf` extra adı uyumluluk için korunur; parser paketleri artık temel kuruluma dahildir.
Sonraki görevler için `ml` ve `storage` grupları isteğe bağlıdır.
Paket kurulumu tek başına embedding modeli indirmez.

## Dosya yapısı

```text
app.py
src/careermatch/
  config.py
  services/
  providers/
  storage/
  evaluation/
tests/
  unit/
  integration/
  e2e/
  fixtures/
configs/
scripts/
docs/
data/
  samples/
.github/workflows/ci.yml
```

Mimari: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
Görev sonuçları: [docs/SETUP.md](docs/SETUP.md).

## Veri ve gizli bilgiler

`.env`, gerçek CV dosyaları, `data/raw/`, `data/processed/`, SQLite veritabanları
ve `artifacts/` Git dışında tutulur. `data/samples/` yalnızca sentetik veya
paylaşım izni doğrulanmış örnekler içindir.

CV veri setinin kullanım koşulları çözülmeyi bekliyor. Varsayılan sağlayıcı kataloğunda canlı erişim kapalı. TF-IDF ve hibrit değerlendirmede sentetik vakalar kullanılır.

## Görev 02 — Dataset denetimi

Ayrı CSV yükleme, toplu kalite denetimi, sınırlı embedding incelemesi ve opsiyonel
indirme CLI'si eklendi. Tam veri lisansı/kökeni çözümlenmediği için indirme yapılmadı.
Sentetik testler gerçek veri bulgusu değildir.

- [Denetim raporu](docs/DATASET_AUDIT.md)
- [Lisans incelemesi](docs/DATASET_LICENSE_REVIEW.md)
- [Kullanım politikası](docs/DATASET_USAGE_POLICY.md)
- [Komutlar ve yeniden üretim](docs/DATASET_AUDIT_COMMANDS.md)

Gerçek veriyi indirmek için opsiyonel `data` grubu tanımlıdır; ağsız testler bunu
gerektirmez. Varsayılan inceleme belgesi indirmeyi engeller. Bu aşama model eğitmez.

## Görev 04 — PDF/DOCX CV okuma

`careermatch.parsing.parse_resume` belgeyi bellekte normalize metne dönüştürür.
Boyut, dosya türü, PDF sayfa ve DOCX ZIP/XML kaynak sınırları uygulanır.
`create_candidate_profile` metni ve uyarıları mevcut CandidateProfile'e aktarır;
beceri, deneyim veya rol tahmin etmez. Task 14 arayüzü bu ayrıştırıcıyı kullanır. Görüntü tabanlı belgeler için OCR desteği yoktur.

Mevcut sanal ortamı güncellemek için `python -m pip install -e ".[dev,baseline]"` kullanın.
API ve güvenlik sınırları: [docs/CV_PARSING.md](docs/CV_PARSING.md).

## Görev 07 — TF-IDF eşleştirme

`careermatch.matching` mevcut CandidateProfile ve CanonicalJob sözleşmeleriyle
eğitim-only TF-IDF/kosinüs sıralaması sağlar. EN/TR metin, teknik terimler,
Top-K, kontrollü sözcüksel açıklama ve isteğe bağlı JSON artifact desteği vardır.
`baseline` extra NumPy, SciPy ve scikit-learn içerir; `ml` grubunu kurmak gerekmez.
Streamlit arayüzü sözcüksel sıralamaya Task 13 öneri servisi üzerinden erişir.

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_tfidf.py
```

Komut yalnızca ayrı sentetik eğitim/test fixture'larını kullanır ve Git dışında
değerlendirme raporu üretir. Mevcut raporu ezmez; tekrar için yeni --output seçin.
Tasarım, gerçek metrikler, ölçülen sınırlar ve kullanım:
[docs/TFIDF_BASELINE.md](docs/TFIDF_BASELINE.md).

## Görev 08 — Yerel semantik eşleştirme

`careermatch.matching.embeddings` frozen multilingual E5 Small ile EN/TR
query/passage retrieval sağlar. Model kullanıcı CV'sini dış servise göndermez.
Normal import, UI veya testler model indirmez; kurulum ve edinme açık adımlardır.
Hafif TF-IDF kurulumu korunur. Semantik CPU kurulumu için:

```powershell
.\.venv\Scripts\python.exe -m pip install "torch>=2.6,<3" --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -e ".[dev,baseline,embeddings]"
.\.venv\Scripts\python.exe scripts/download_embedding_model.py
.\.venv\Scripts\python.exe scripts/smoke_embedding_model.py
.\.venv\Scripts\python.exe scripts/evaluate_embeddings.py
```

Model ve raporlar Git dışında tutulur. Mevcut raporlar ezilmez; yeniden çalıştırma
için yeni --output adı verin. Standart CI ağır ML paketleri gerektirmeyen fake
backend testlerini çalıştırır; gerçek model için ayrı manuel workflow vardır.
[Semantik kullanım ve gerçek ölçümler](docs/SEMANTIC_EMBEDDINGS.md),
[model/lisans incelemesi](docs/EMBEDDING_MODEL_REVIEW.md),
[TF-IDF karşılaştırması](docs/MODEL_COMPARISON.md).


## Hibrit ilan sıralaması

Task 09, mevcut TF-IDF ve yerel E5 sıralarını RRF ile birleştirir. Kullanıcının beceri onayları, ilan gereksinimleri, bilinen deneyim ve açık rol tercihi nihai puana ayrı bileşenler olarak girer. Her sonuçta bilgi kapsamı, beceri açıkları ve Türkçe veya İngilizce açıklama bulunur.

- [HybridRanker kullanımı ve puanlama politikası](docs/HYBRID_RANKING.md)
- [Gerçek E5 kıyası, ablasyonlar ve ölçülen gecikme](docs/HYBRID_EVALUATION.md)

## Task 10 — Şirket ilan panoları

Lever ve Greenhouse adaptörleri, izinli panolardan alınan ilanları geçici bellekte `CanonicalJob` kayıtlarına dönüştürür. Yerel filtreler ve mevcut hibrit sıralayıcı bu kayıtlarla çalışabilir. Jooble REST erişimi sağlanamadığı için şirket panosu API'leriyle devam edildi.

- [Sağlayıcı kurulumu ve doğrulama komutları](docs/PUBLIC_JOB_PROVIDERS.md)
- [Katalog, resmî API belgeleri ve izin durumu](docs/PUBLIC_JOB_API_REVIEW.md)

## Task 11 — Jobicy canlı uzaktan ilan akışı

Jobicy ilanları özgün kaynak bağlantısıyla alınır. Coğrafya, uzaktan çalışma ve ilan durumu yerelde doğrulanır. Onaylı E5 ve mevcut hibrit sıralayıcı ile canlı doğrulamada 20 aktif ilan işlendi.

```powershell
.\.venv\Scripts\python.exe scripts/check_jobicy.py
.\.venv\Scripts\python.exe scripts/smoke_jobicy_matching.py --live --preset turkey-tech --check-count 20
```

- [Entegrasyon ve ölçülen sonuçlar](docs/JOBICY_INTEGRATION.md)
- [Resmî API ve adil kullanım incelemesi](docs/JOBICY_API_REVIEW.md)

Güncel yol haritası Task 12 SQLite, önbellek ve ilan tazeliği, Task 13 öneri servisi, Task 14 Streamlit arayüzü, Task 15 model karşılaştırması ve keşifsel değerlendirme ve Task 16 son test, güvenlik ve teslimatı kapsar.

## Task 15 model evaluation

The production default is `legacy`. Both experimental profiles remain available for research. Weighted RRF achieved the highest exploratory NDCG@5 on a small AI-assisted synthetic population with no completed human review. [Final production decision](docs/FINAL_MODEL_DECISION.md) and [academic results and limitations](docs/ACADEMIC_EVALUATION_SUMMARY.md). See the [development findings and frozen selection](docs/FINAL_MODEL_EVALUATION.md), [offline commands](docs/EVALUATION_PROTOCOL.md) and [independent annotation guide](docs/EVALUATION_ANNOTATION_GUIDE.md).

The [exploratory runner guide](docs/EXPLORATORY_EVALUATION_RUNNER.md) documents offline validation, the two frozen label variants and the separate scoring command.
