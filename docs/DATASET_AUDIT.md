# Dataset denetimi — Görev 02

Tarih: **17 Kasım 2026**. Dal: `data/dataset-audit`.

**Gerçek CSV denetimi tamamlanmadı:** lisans ve veri kökeni çözümlenmediği için
tam veri indirilmedi. Aşağıdaki belge metadata bulguları, uygulanmış kontroller
ve açıkça ayrılmış sentetik doğrulamayı içerir. Yerel gerçek veri metrikleri yoktur.

## 1. Genel bakış

Amaç CV–ilan eşleştirme verisinin araştırma için kullanılabilirliğini incelemektir.
Bu görev model eğitmez, sıralayıcı kurmaz ve kalıcı train/test ayrımı üretmez.

## 2. Kaynak ve sürüm

[Dataset kartı](https://huggingface.co/datasets/nonameee12233/job-resume-matching/blob/main/README.md)
ve [dosya ağacı](https://huggingface.co/datasets/nonameee12233/job-resume-matching/tree/main)
incelendi. Gözlenen sürüm referansı:
`6186dded39f983b96a1a2eb4d1ecf365a90a46f9`.
Bu bir yerel indirme manifesti değildir.
Kanıt ve karar: [DATASET_LICENSE_REVIEW.md](DATASET_LICENSE_REVIEW.md).

## 3. Dosya yapısı

`cv.csv`, `job.csv`, `matches.csv` farklı şemalı bağımsız tablolardır.
Hub görüntüleyicisinin şema birleştirme hatası veri dosyasının bozuk olduğunu
tek başına kanıtlamaz. Üç dosya ayrı okunur.

## 4. Kayıt sayıları

| Tablo | Belgede bildirilen | Yerel gerçek ölçüm |
|---|---:|---|
| CV | 9.544 | Doğrulanmadı |
| İlan | 1.167 | Doğrulanmadı |
| Eşleşme | 122.560 | Doğrulanmadı |

Bu sayılar hiçbir test başarısı veya CSV sayımı olarak sunulmaz.

## 5. Kolonlar ve veri tipleri

Temel anahtarlar aday ve ilan kimlikleridir; biçimleri bozulmadan metin olarak
korunur. CV metni, beceri listesi, deneyim ve kategori; ilan açıklaması, gerekli
deneyim ve kategori; çiftlerde etiket, skorlar ve aday içi sıra incelenir.
Kartta embeddingler metin içinde 768 boyutlu vektör olarak tanımlıdır.

Yükleyici her dosyanın minimum gerekli kolonlarını doğrular; opsiyonel alan
yoksa denetim o alanı mevcut değil olarak raporlar. `schema_summary` bilinen
kolon açıklamalarını, gözlenen tip sınıfını ve eksik sayısını üretir.
Tanımsız kolon adları gizlenir. Gerçek dosya tipleri henüz ölçülmedi.

## 6. Eksik değerler

Boş/yalnızca boşluk içeren hücreler sayılır; metinsel `NaN` gibi işaretler
kendiliğinden kimlik boşluğuna çevrilmez. Sayısal alanlarda bunlar non-finite
olarak raporlanır. Embedding kolonu bellekte tutulmadığı için tam kolondaki
eksik sayısı sıfırmış gibi gösterilmez. Gerçek dağılımlar doğrulanmadı.

## 7. Tekrarlar

Aday/ilan kimliği, aday–ilan çifti, aynı aday içindeki sıra ve tutarsız çift
skorları sayılır. Metinlerde harf büyüklüğü/boşluk normalizasyonuyla tekrarlar
incelenir. İlanlarda kelime kümesi Jaccard eşiği 0,90 olan sınırlı yakın-tekrar
taraması vardır; karşılaştırma bütçesi ve kesilme durumu açıkça raporlanır.
Kelime sırası kaybolduğu için bu bir anlamsal eşdeğerlik testi değildir.
Gerçek tekrar oranları bilinmiyor.

## 8. Kategori dağılımları

Bildirilen kategoriler üzerinden sayım altyapısı vardır; tanımsız değerler
kişisel bilgi sızdırmamak için tek gizlenmiş grupta toplanır.
Kartın İngilizce etiketi TR performansına kanıt değildir. Yerel kategori ve
meslek temsili ölçülmedi.

## 9. Etiketler

Kart yalnızca zayıf/orta/güçlü pozitif etiketleri tarif eder. Dosyada gerçekten
negatif bulunup bulunmadığı doğrulanmadı. Araç gözlenen bilinen negatifleri,
tanımsız etiketleri ve çoğunluk oranını ayrı raporlar. Görülmeyen çift **negatif
değildir**. Azınlık sınıfı/çoğunluk oranı ve grup dağılımı deney öncesi ölçülmelidir.

## 10. Skorlar ve deneyim

Finite sayılar için min/max/ortalama ve yüzdelikler; boş, hatalı, non-finite,
aralık dışı ve tam sayı olmayan sıra değerleri ayrı sayılır.
Normalize skorlar için 0–1, semantik kosinüs için -1–1 kontrolü kullanılır.
`raw_score` için formül bilinmeden sabit bir aralık dayatılmaz.
Deneyimde negatifler ve inceleme için 80 yıl üzeri değerler işaretlenir;
veri otomatik düzeltilmez. Gerçek skor dağılımları bilinmiyor.

## 11. Embedding incelemesi

JSON ve Python liste sabitleri `json.loads` / `ast.literal_eval` ile, uzunluk
sınırı altında ayrıştırılır; `eval()` kullanılmaz. Boş, bozuk, liste olmayan,
sayısal olmayan, bool, non-finite ve boyutu beklenenden farklı değerler ayırt edilir.
Varsayılan örneklem ilk 20 satırdır; bütün vektörlerin geçerli olduğu sonucu
çıkarılmaz. Gerçek dosya örneklemi bu oturumda yapılmadı.

Model kimliği doğrulanmadı. İleride CV ve ilanların her ikisi aynı açıkça seçilmiş
model/sürümle yeniden encode edilmelidir; yalnızca boyut eşitliği uyumluluk değildir.

## 12. Referans bütünlüğü

Eşleşmelerin aday/ilan anahtarları ana tablolara karşı kontrol edilir.
Boş referanslar, bulunmayan kimliklere giden satırlar ve eşleşmelerde görünmeyen
ana kayıtların sayıları ayrıdır. Aday ve ilan başına çift sayıları raporlanır.
Gerçek yetim kayıt sayısı bilinmiyor.

## 13. Sızıntı ve etiket kaynağı

`final_score` ile bileşenleri, etiket ve sıra alanları aynı üretim zincirinden
geliyorsa bunlarla hedefi tahmin etmek bağımsız kalite kanıtı oluşturmaz.
Araç etiket başına final skor dağılımı, bileşen korelasyonu ve sıra–skor
uyumsuzluklarını inceler. Korelasyon formülü veya etiket üretimini kanıtlamaz;
üretim kodu ve bağımsız insan yargısı gerekir.

Çiftleri rastgele bölmek aynı aday ve ilanı farklı kümelere taşıyabilir.
Kimliği farklı ama metni tekrar eden profiller de grup sızıntısı yaratabilir.
Gerçek bağıntılar ve üretim formülü doğrulanmadı.

## 14. Gizlilik ve lisans sınırları

Karar çözümlenmemiştir. Gerçek/sentetik/karma köken, anonimleştirme ve rıza bilinmiyor.
Raporlarda gerçek CV örneği yoktur. İndirme ve gerçek veri CLI'si inceleme kapısını
kontrol eder. [Kullanım politikası](DATASET_USAGE_POLICY.md) uygulanır.

## 15. Önerilen ön işleme

İzin sonrası sürüm ve checksum kaydet; üç şemayı doğrula; kimlikleri koru;
geçersiz sayıları düzeltmeden önce kaynakla karşılaştır; beceri listelerini
doğrula; tekrar gruplarını belirle; metin/kimlik bağlantılarını denetle.
Kendi embedding uzayını daha sonraki görevde oluştur. Dönüşümlerde ham veriyi koru.

## 16. Train/validation/test tasarımı

Yeni aday değerlendirmesinde örneğin sabit seed ile aday gruplarını %70/%15/%15
ayır; normalize tekrar CV gruplarını birlikte tut. Kategori dağılımlarını mümkün
olduğu ölçüde grup düzeyinde izle. Aynı ilan kataloğunun kümelerde bulunması bu
deneyde mümkündür ve bilinen işlere yeni aday genellemesini ölçer.

Yeni ilan deneyinde iş kimlikleri ve tekrar ilan grupları ayrılır; bu kez adaylar
ortak olabilir. İkisinin de yeni olduğu deney için her iki varlık kümesi ayrılır,
kesişen çiftlerin çıkarılma miktarı ve kapsama kaybı açıklanır. Güvenilir zaman
damgaları olmadan zamana göre split önerisi uygulanamaz.

TF-IDF, sözlük, normalizasyon ve her öğrenilen dönüşüm yalnızca train'de fit olur.
Ağırlıklar validation'da seçilir; test ayarlama için kullanılmaz. İnsan etiketli
bağımsız alt küme gerekir; eksik çiftleri negatif varsayarak Precision/F1
hesaplanmaz. Gruplara göre belirsizlik ve sınıf kapsaması ayrıca açıklanır.
Bu görev hiçbir kalıcı split yazmaz.

## 17. Uygunluk kararı

Mevcut kanıtla gerçek veri eğitim deneyi için onaylanmadı. Sentetik veri
yükleyici/denetim doğrulaması için uygundur; model kalitesi veya işe alım
başarısı hakkında kanıt sağlamaz. TR/EN ve gerçek canlı ilanlara genelleme
ayrı, izinli veri ve bağımsız değerlendirme gerektirir.

## 18. Doğrulama, açık işler ve sonraki adım

Sentetik fixture 4 CV satırı, 3 ilan ve 7 çift içerir; kasten kalite sorunları taşır.
Gerçek çalıştırmadan üretilen toplu bulgular aşağıdaki bölüme kaydedilmiştir.
Tam gerçek CSV sayımları, checksumlar, PII taraması, negatif sınıf varlığı,
etiket üretimi ve embedding modeli doğrulanmadı.

İlk sonraki adım kaynak sahibinden izin/köken ve anonimleştirme kanıtlarının
edinilmesidir. Güncellenmiş inceleme belgesi olmadan indirme yapılmamalıdır.
Görev 03 bu çalışmada başlatılmaz.

## Gerçek çalıştırma: yalnızca sentetik fixture

**Bu bölüm Hugging Face verisinin ölçümü değildir.** Sadece repoda açıkça sentetik olarak tutulan fixture'ın CLI çıktısıdır.

| Ölçüm | Sentetik sonuç |
|---|---:|
| CV / ilan / çift satırı | 4 / 3 / 7 |
| Benzersiz aday / ilan kimliği | 3 / 3 |
| Fazladan tekrar aday / çift | 1 / 1 |
| Bulunmayan aday / ilan referansı içeren satır | 1 / 1 |
| Çakışan aday içi sıra | 1 |
| Skorla ters sıradaki komşu çift | 1 |
| Boş CV metni | 1 |
| Normalizasyon sonrası tekrar ilan fazlası | 1 |
| Yakın-tekrar ilan çifti | 1 |

Sentetik etiket dağılımı: `{"OTHER_REDACTED": 1, "medium_positive": 2, "strong_positive": 1, "weak_positive": 3}`. Tanımsız etiket gizlenmiştir; bu sentetik fixture pozitif-only kaynak hakkında çıkarım sağlamaz.

CV embedding örneklemi (beklenen boyut 3): `{"dimension_mismatch": 1, "malformed": 1, "non_finite": 1, "valid": 1}`. İlan örneklemi: `{"missing": 1, "valid": 2}`. Bu sayılar gerçek 768 boyutlu vektörleri doğrulamaz.

Geçersiz deneyim, non-finite değerler, aralık dışı skorlar, hatalı beceri listeleri ve özel metin/kimlik sızıntısının engellenmesi sentetik senaryolarda denetlendi.

## Çalıştırılan kontroller

Komut: `python -m ruff check .`, çıkış: 0.

```text
All checks passed!
```

Komut: `python -m pytest -q`, çıkış: 0.

```text
....................................................................     [100%]
68 passed in 1.28s
```

Komut: `python -m pip check`, çıkış: 0.

```text
No broken requirements found.
```

CLI denetimi başarıyla rapor oluşturdu (çıkış 0). İndirme CLI'si mevcut unresolved incelemede beklenen çıkış 2 ile durdu; tam veri indirilmedi. Ham/çıktı dosyaları `data/raw/` ve `data/processed/` altında Git dışındadır.

24 Python dosyası AST ve token kontrolünden geçti; yorum satırı yok. Git dışlamaları, sentetik fixture istisnaları ve `git diff --check` doğrulandı. `ruff --show-files` ile yeni veri paketinin de tarandığı görüldü. App/CI ve önceki test dosyaları değişmedi; main referansı korundu.

Opsiyonel `huggingface-hub` paketi kurulmadı ve gerçek Hub indirmesi denenmedi. İndirme yolu enjekte edilmiş ağsız sahte taşıyıcıyla test edildi. İlk kontrolde bulunan Ruff dışlama kapsamı ve uzun satırlar düzeltildi; yukarıdaki sonuçlar son çalıştırmaya aittir. GitHub CI bu oturumda tetiklenmedi.

## Değişen dosyalar

- `.gitignore`
- `README.md`
- `configs/dataset_access_review.json`
- `docs/ARCHITECTURE.md`
- `docs/DATASET_AUDIT.md`
- `docs/DATASET_AUDIT_COMMANDS.md`
- `docs/DATASET_LICENSE_REVIEW.md`
- `docs/DATASET_USAGE_POLICY.md`
- `pyproject.toml`
- `scripts/README.md`
- `scripts/download_dataset.py`
- `scripts/inspect_dataset.py`
- `src/careermatch/data/__init__.py`
- `src/careermatch/data/acquire.py`
- `src/careermatch/data/audit.py`
- `src/careermatch/data/cli.py`
- `src/careermatch/data/embeddings.py`
- `src/careermatch/data/loader.py`
- `src/careermatch/data/privacy.py`
- `src/careermatch/data/reporting.py`
- `tests/conftest.py`
- `tests/fixtures/dataset/README.md`
- `tests/fixtures/dataset/cv.csv`
- `tests/fixtures/dataset/job.csv`
- `tests/fixtures/dataset/matches.csv`
- `tests/integration/test_dataset_pipeline.py`
- `tests/unit/test_dataset_acquire.py`
- `tests/unit/test_dataset_audit.py`
- `tests/unit/test_dataset_loader.py`

Bütün Python doğrulama komutları proje içindeki `.venv\Scripts\python.exe` ile çalıştırılmıştır. Önceki 7 test ve yeni dataset senaryoları birlikte geçmiştir.

Ruff dışlama kuralı proje köküne bağlanmıştır; [resmî desen açıklaması](https://docs.astral.sh/ruff/settings/#extend-exclude).

## Önerilen Git bilgileri

Commit: `data: add privacy-safe dataset audit and license review`.

PR: `Task 02: dataset audit, license review and guarded acquisition`.

Commit, push veya merge yapılmadı.
