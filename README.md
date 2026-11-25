# CareerMatch AI

Türkçe ve İngilizce CV'leri iş ilanlarıyla açıklanabilir biçimde eşleştirmeyi
hedefleyen Python projesi.

## Mevcut durum

Görev 01: proje iskeleti, ortam ayarları, Streamlit başlangıç sayfası,
pytest, Ruff ve GitHub Actions CI hazırlanmıştır. CV okuma, beceri çıkarma,
sıralama ve canlı ilan bağlantıları sonraki görevlerdedir.

Başlangıç sayfası API anahtarı, veri seti ve model indirmesi gerektirmez.

## Kurulum

Python 3.11 kurulu olmalıdır. Depo kökünde Windows PowerShell ile:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,baseline]"
Copy-Item .env.example .env
```

`.env` isteğe bağlıdır. `JOOBLE_API_KEY` boş bırakılabilir.
Sanal ortamı etkinleştirmek zorunlu değildir; komutlar doğrudan ortamın Python'unu kullanır.

## Çalıştırma

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Tarayıcıda `http://localhost:8501` adresini açın. Durdurmak için terminalde
`Ctrl+C` kullanın.

## Doğrulama

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

CI, Python 3.11 üzerinde aynı kontrolleri API anahtarı ve model olmadan çalıştırır.
UI smoke testi, Streamlit AppTest ile başlangıç sayfasını çalıştırır.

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

Veri seti lisansı ve sağlayıcı koşulları henüz doğrulanmamıştır. Bu kurulumda veri
seti indirilmez, canlı sağlayıcı çağrılmaz ve eşleşme skoru üretilmez.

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
beceri, deneyim veya rol tahmin etmez. UI bağlantısı ve OCR henüz eklenmemiştir.

Mevcut sanal ortamı güncellemek için `python -m pip install -e ".[dev,baseline]"` kullanın.
API ve güvenlik sınırları: [docs/CV_PARSING.md](docs/CV_PARSING.md).

## Görev 07 — TF-IDF eşleştirme

`careermatch.matching` mevcut CandidateProfile ve CanonicalJob sözleşmeleriyle
eğitim-only TF-IDF/kosinüs sıralaması sağlar. EN/TR metin, teknik terimler,
Top-K, kontrollü sözcüksel açıklama ve isteğe bağlı JSON artifact desteği vardır.
`baseline` extra NumPy, SciPy ve scikit-learn içerir; `ml` grubunu kurmak gerekmez.
UI ve canlı sağlayıcı bağlantısı bu katmana henüz bağlanmamıştır.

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
