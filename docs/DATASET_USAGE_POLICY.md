# Veri seti kullanım politikası

Tarih: 17 Kasım 2026. Görev 02, `data/dataset-audit`.

- Gerçek ham CSV dosyaları yalnızca Git dışında tutulan `data/raw/` altında bulunur.
- İşlenmiş veri ve denetim çıktıları `data/processed/` altında tutulur ve commit edilmez.
- Kullanıcının CV'si, iletişim bilgisi ve serbest CV metni repoya veya loglara yazılmaz.
- Kişisel bilgi içeren model çıktıları, embeddingler ve örnek kayıtlar yayımlanmaz.
- API anahtarları, Hub tokenları ve `.env` Git dışında kalır.
- Test fixture'ları sentetiktir; gerçek kayıtlar fixture adı altında eklenmez.
- Herkese açık veri, istatistik ve ağırlık paylaşımı kaynak izni ve gizlilik
  incelemesinden geçer. Küçük gruplarla yeniden tanımlama riski ayrıca değerlendirilir.
- Lisans etiketi, veri kaynağının izin zincirinin yerine geçmez.

## Git koruması

Mevcut `data/raw/`, `data/processed/`, `data/cvs/`, `artifacts/`,
`.env*`, sanal ortam ve PDF/DOCX kuralları korunur.
Ek olarak `cv.csv`, `job.csv`, `matches.csv` yanlış yere kopyalansa da dışlanır.
Yalnızca `tests/fixtures/dataset/` altındaki açıkça sentetik üç CSV istisnadır.
Vektör/dataset ikilileri ve yerel Hub cache'i de dışlanır.

Git ignore bir erişim kontrolü veya anonimleştirme sistemi değildir; daha önce
izlenen dosyaları otomatik çıkarmayacağı için değişiklikler her teslimde incelenir.

## Denetim raporları

Araç kayıt metni, aday/ilan kimliği veya beceri değerlerini dışarı aktarmaz.
Sadece tanınan kategori ve etiketler açık adla sayılır; diğer değerler
`OTHER_REDACTED`, bilinmeyen kolon adları numaralı yer tutucular olur.
Hata mesajlarında hatalı hücre içerikleri gösterilmez.

E-posta/telefon benzeri alanların yalnızca toplu sayısı raporlanır. Bu dar tarama
isim/adres denetimi değildir. Toplu sonuçların yayımlanması ayrıca gözden geçirilir.
Dosya checksumları ve sürüm bilgisi yeniden üretim içindir.

## Mevcut karar

Gerçek veri için lisans, köken ve gizlilik durumu çözümlenmemiştir.
Bu görevde tam veri indirilmez ve işlenmez. Üretim verisi incelemesi
`configs/dataset_access_review.json` ile kayıt altına alınır; indirme ve gerçek
veri CLI'si bunu kontrol eder. Sentetik modu bir kullanım izni oluşturmaz.

Yerel ham verinin ve cache'in tutulma/silinme süresi amaçla sınırlandırılmalıdır.
Bu görev otomatik silme, üçüncü taraf paylaşımı veya model eğitimi yapmaz.
