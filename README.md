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
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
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

Temel kurulum Streamlit, pydantic-settings ve httpx içerir. Geliştirme araçları
`dev` grubundadır. Sonraki görevler için `pdf`, `ml` ve `storage` ek
bağımlılık grupları tanımlıdır; Görev 01 için kurulmaları gerekmez.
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
