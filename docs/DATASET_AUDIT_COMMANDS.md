# Dataset denetimi komutları

Python 3.11 sanal ortamı, mevcut editable kurulum kullanılır. Yeni zorunlu paket yoktur.
Aşağıdaki komutlar PowerShell içindir.

## Ağsız sentetik denetim

```powershell
New-Item -ItemType Directory -Force data/raw/synthetic_audit | Out-Null
Copy-Item tests/fixtures/dataset/*.csv data/raw/synthetic_audit/
.\.venv\Scripts\python.exe scripts/inspect_dataset.py --source-kind synthetic --input-dir data/raw/synthetic_audit --expected-embedding-dimension 3
```

Çıktı: Git dışında `data/processed/dataset_audit/audit.json` ve `audit.md`.
Tekrar çalıştırmada mevcut raporlar korunur; değiştirmek için açıkça `--overwrite`
ekleyin. Fixture'lar gerçek veri bulgusu değildir.
Temel tablolar embedding değerlerini saklamaz; örneklem CSV'yi tekrar tarar.
Metin istatistikleri için diğer metin alanları bellekte geçici olarak tutulur.
Yakın-tekrar taraması karşılaştırma bütçelidir.

## İzin incelemesi sonrası opsiyonel indirme

**Mevcut durum unresolved olduğu için bu yol şu anda engellenir.**
Bu komutları çalıştırmak izin belgesini kendiliğinden onaylamaz.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[data]"
.\.venv\Scripts\python.exe scripts/download_dataset.py
.\.venv\Scripts\python.exe scripts/inspect_dataset.py
```

Tam commit SHA, inceleyen kişi/tarih, HTTPS kanıtları ve lisans/köken/gizlilik
kararları `configs/dataset_access_review.json` içinde bulunmalıdır.
Üç dosya `hf_hub_download` ile ayrı ayrı, aynı SHA'dan staging klasörüne alınır.
Boyutlar ve SHA-256 hesaplanır; başarılı doğrulamadan sonra ham klasöre geçirilir.
Manifest son yazılır. Ağ hatasında önceki ham dosyalar değiştirilmez.
İşletim sistemi hatası son taşıma aşamasını keserse manifest/dosyalar yeniden
doğrulanmalıdır; işlem tüm dosyalar için atomik bir veritabanı işlemi değildir.

Hedef `data/raw/job_resume_matching/` olarak sabittir.
`--overwrite` olmadan mevcut dosyalar değiştirilmez. Hub cache'i staging altında tutulur.
İndirme sırasında cache arka uçları ek yerel cache kullanabilir; token ve cache
ayarları da proje dışına kişisel veri yaymayacak şekilde ayrıca yönetilmelidir.
Kütüphane importunda veya testlerde otomatik indirme yoktur.
Gerçek veri CLI'si inceleme sürümü ile manifesti ve checksumları karşılaştırır.

İndirme kütüphanesi için [resmî Hugging Face rehberi](https://huggingface.co/docs/huggingface_hub/guides/download)
esas alınmıştır.

## Kontroller

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pip check
```

Dataset testleri haricî bağlantı kurmaya çalışan soketleri reddeden bir fixture
kullanır; gerçek CV, Hub tokenı veya model gerektirmez.
Uygulama, CI, mevcut testler ve `main` değiştirilmez.
