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
