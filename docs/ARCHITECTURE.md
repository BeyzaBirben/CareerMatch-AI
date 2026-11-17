# Mimari

Uygulama Python 3.11 ve Streamlit ile geliştirilecektir. Görev 01 yalnızca
başlangıç sayfasını, ortam ayarlarını, paket yapısını ve doğrulama altyapısını içerir.

| Konum | Sorumluluk |
|---|---|
| `app.py` | Streamlit giriş noktası |
| `src/careermatch/config.py` | Ortam ayarları ve gizli anahtar tipi |
| `src/careermatch/services/` | CV işleme ve sıralama servisleri |
| `src/careermatch/providers/` | İlan sağlayıcı adaptörleri |
| `src/careermatch/storage/` | SQLite saklama ve önbellek |
| `src/careermatch/evaluation/` | Bağımsız deney ve değerlendirme hattı |
| `configs/` | Paylaşılabilir yapılandırma örnekleri |
| `tests/` | Birim, entegrasyon ve ileride uçtan uca testler |

Servis, sağlayıcı, saklama ve değerlendirme paketleri şu anda boş iskelettir.
Arayüz ileride servisleri çağıracak; HTTP ve model işlemleri arayüzde uygulanmayacaktır.
Canlı, önbellek, demo ve tarihsel veri etiketleri sonraki görevlerde ayrı tutulacaktır.

Gerçek CV, API anahtarı, ham/işlenmiş veri ve model dosyaları Git dışında tutulur.
Kurulum sırasında API isteği yapılmaz, veri seti veya model indirilmez.
