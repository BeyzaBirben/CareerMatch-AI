# Görev 04 — Güvenli PDF/DOCX CV okuma

Tarih: **17 Kasım 2026**. Dal: `feature/cv-parsing`.
Gerçek CV, dataset veya model kullanılmadı. Yalnızca bellekte üretilmiş sentetik
belgelerle doğrulama yapıldı. OCR, beceri çıkarma, rol/deneyim tahmini, ranking ve
sağlayıcı HTTP entegrasyonu bu görevin kapsamında değildir.

## 1. Mimari ve bağımlılıklar

`careermatch.parsing`, Streamlit'ten bağımsız bir Python paketidir.

| Dosya | Sorumluluk |
|---|---|
| validation.py | Dosya adı, MIME, imza, sınırlı okuma ve DOCX ZIP/XML ön incelemesi |
| limits.py | Pozitif ve üst sınırları doğrulanmış kaynak ayarları |
| pdf_parser.py | Bellekten PDF açma, sayfa/blok sırası, kısmi çıkarım |
| docx_parser.py | Bellekten Word açma, paragraf/tablo ve iç içe hücre sırası |
| normalization.py | Yapıyı koruyan NFC ve boşluk normalizasyonu |
| models.py | Hassas metni varsayılan çıktıda gizleyen ParsedResume |
| exceptions.py | Sabit hata ve uyarı kodları |
| service.py | Birleştirilmiş giriş noktası ve CandidateProfile dönüşümü |

PyMuPDF, python-docx ve doğrudan kullanılan lxml temel bağımlılıklardadır.
python-docx zaten lxml kullanır; ayrıca XML güvenlik ön incelemesinde de kullanılır.
Mevcut `pdf` extra adı geriye dönük uyumluluk için korunur.
Bu sayede mevcut CI'nin `pip install -e ".[dev]"` komutu parser testlerini de
kurar. OCR, ek font paketi, ML modeli veya GPU bağımlılığı eklenmedi.

## 2. Desteklenen girdiler

```python
parsed = parse_resume(
    content=uploaded_bytes,
    filename="candidate.pdf",
    mime_type="application/pdf",
)
candidate = create_candidate_profile(parsed)
```

Servis bytes veya binary stream kabul eder. Bytearray/memoryview da desteklenir.
Dosya yolu ve URL girdi olarak açılmaz. Bir stream seek destekliyorsa baştan
okunur, önceki konumu geri yüklenir ve stream kapatılmaz. Seek desteklemeyen
stream mevcut konumundan okunur. Kısa okumalar biriktirilir; limite bir byte
eklenerek fazla yük tespit edilir. Text stream reddedilir.

filename yalnızca doğrulama içindir; diske yazma hedefi değildir. Yol ayırıcıları,
URL, Windows özel karakterleri ve kontrol/bidi karakterleri reddedilir.
Türkçe Unicode dosya adları ve büyük harf uzantılar kabul edilir.

## 3. Dosya türü ve imza kontrolü

PDF ve DOCX uzantıları desteklenir. DOC, DOCM ve diğer türler reddedilir.
MIME verilirse PDF veya DOCX MIME'ı ile eşleşmelidir. application/octet-stream
nötr kabul edilir; içerik kontrolünün yerine geçmez.

PDF başta `%PDF-`, sonda izin verilen padding dışında `%%EOF` taşımalıdır.
Sonrasında gerçek PDF kütüphanesiyle açılabilmesi gerekir. Bu katı kural,
bazı okuyucuların onarabildiği eksik/kırpılmış dosyaları da reddedebilir.

DOCX ZIP imzası yanında [Content_Types].xml, _rels/.rels, word/document.xml,
Word body ve officeDocument ilişkisinin tutarlı olması aranır.
Standart Word ana içerik türü doğrulanır. Sadece ZIP olmak DOCX olmak değildir.

## 4. Yapılandırılabilir kaynak sınırları

| Ayar | Varsayılan |
|---|---:|
| max_upload_bytes | 5 MiB = 5.242.880 byte |
| max_pages | 30 PDF sayfası |
| max_characters | 200.000 ham çıkarım karakteri için bütçe |
| max_pdf_objects | 20.000 xref nesnesi |
| max_blocks_per_page | 2.000 |
| max_archive_entries | 256 |
| max_uncompressed_bytes | 20 MiB |
| max_entry_bytes | 8 MiB |
| max_compression_ratio | 100 |
| max_xml_nodes | 200.000 toplam XML düğümü |
| max_table_cells | 5.000 mantıksal hücre |
| max_nesting_depth | 12 iç içe tablo seviyesi |

Sınırlar `ParsingLimits` ile verilir. Bool, negatif, sıfır veya aşırı üst
değerler kabul edilmez. Yükleme için üst ayar 20 MiB, PDF sayfa üst ayarı 100'dür;
diğer üst sınırlar limits.py içinde açıktır. Kaynak bütçesi aşımında metin sessizce
kesilmez; güvenli hata verilir. Sınırdaki bölüm ayraçları da bütçeye dahil olabilir.

```python
from careermatch.parsing import ParsingLimits

limits = ParsingLimits(max_upload_bytes=3 * 1024 * 1024, max_pages=10)
```

16-B ile uygulama ve CandidateService varsayılan olarak 5 MiB kabul eder. Daha düşük bir sınır için ortamda veya .env dosyasında CAREERMATCH_UPLOAD_LIMIT_MB=1 gibi bir tam sayı kullanın. 1–5 etkin sınırdır. Geriye uyumluluk için 6–20 değerleri okunur ve uygulamada 5 MiB ile sınırlanır. Diğer değerler doğrulamada reddedilir. Streamlit aktarım tavanı ayrıca .streamlit/config.toml içinde 5 olarak kalır. Uygulama sınırı düşükse sunucuya ulaşan dosya, iş akışına alınmadan reddedilir. Operatör ayarı yokken doğrudan kütüphane çağrıları açıkça verilen ParsingLimits sınırlarını kullanabilir. Operatör ayarı mevcutsa bu çağrılar da etkin sınırı aşamaz.

## 5. PDF stratejisi

PyMuPDF belgeyi doğrudan byte içeriğinden açar. Şifre isteyen veya şifreli PDF
açılmaya çalışılmaz; parola kırma/deneme yapılmaz. Sayfa ve nesne sınırları,
metin çıkarımından önce kontrol edilir. Her sayfa bir kez metin bloklarına ayrılır;
resim verisi metin bloğu çıktısına alınmaz.

Sayfa sırası korunur. Basit tek sütunda bloklar üstten alta sıralanır.
Sayfa ortasında açık bir boşluk bulunan, iki tarafta en az iki bloklu,
dikey olarak örtüşen basit iki sütunda sol sütun sonra sağ sütun okunur.
Ortayı kesen bloklar yalnızca sütunların tamamen üstünde/altında ise bu sıralama
uygulanır; diğer karmaşık iki sütunlarda içerik sırası korunup uyarı üretilir.

Bu geometri sezgiseldir: sağdan sola diller, farklı genişlikte sütunlar, gövde
içindeki tam genişlikli bölümler veya birleşmiş bloklar hatalı sıra verebilir.
Her düzenin kusursuz yeniden kurulacağı iddia edilmez.

Bir sayfa çıkarımı başarısız ama diğerleri kullanılabilir ise kısmi metin ve uyarı
döner. page_count belgedeki bütün sayfaları, page_texts boş/başarısız sayfalar için
boş dizgileri de içerir. PDF kütüphanesinin onardığı belgeler PDF_REPAIRED alır.
Ekli dosyaların içeriği açılmaz; varlığı uyarıyla bildirilir.

## 6. Taranmış PDF ve OCR sınırı

Kullanılabilir metin yoksa NO_EXTRACTABLE_TEXT hatası verilir.
Metinsiz sayfalarda resim nesnesi bulunursa OCR_REQUIRED uyarısı da eklenir.
Boş bir sayfa görüntü içerdiği varsayılarak OCR diye etiketlenmez.
Görüntü içindeki yazı okunmaz, çizimlerden metin uydurulmaz; gizli OCR katmanı varsa
zaten çıkarılabilen metin olarak işlenir. OCR motoru eklenmedi.

## 7. DOCX stratejisi

python-docx belgeyi BytesIO üzerinden açar. Gövde içindeki paragraph/table sırası,
satırların ve hücrelerin sırası korunur. Hücre içi paragraflar ve nested tablolar
sınırlı derinlikte işlenir. Birleştirilmiş hücreler aynı XML hücresi için bir kez
okunur. Tablo hücreleri metinde ` | ` ile, satırlar yeni satırla ayrılır.

Word sayfa düzeni motoru bulunmadığından DOCX page_count **None** olur;
paragraf sayısı veya Word metadata'sı sayfa sayısı gibi sunulmaz.

Header/footer, metin kutuları, izlenen değişiklikler ve altChunk tam olarak
yeniden oluşturulmaz. Bunlar tespit edildiğinde LAYOUT_NOT_FULLY_SUPPORTED gelir.
Gövde dışındaki metin sessiz bir tam çıkarım iddiasıyla sunulmaz.
Liste numaraları, stil, sütun genişliği, görsel konum ve formüller korunmayabilir.

## 8. DOCX ZIP/XML güvenliği

Arşiv diske extract edilmez. Önce entry sayısı, toplam/tekil açılmış boyut ve
sıkıştırma oranı kontrol edilir. Sonra sınırlı okuma ile ZIP CRC ve XML yapıları
incelenir. Yinelenen ad, mutlak yol, .., ters eğik çizgi, symlink ve kontrol
karakterleri reddedilir. Windows normalizasyonundan önceki orig_filename da
incelenir.

XML parser entity çözmez; DTD yüklemez; ağ erişimi ve huge_tree kapalıdır.
DTD içeren UTF-8/UTF-16 belgeler reddedilir. Aşırı gridSpan değerleri Word tablo
nesnesi oluşturulmadan sınırlandırılır. Sadece metadata'daki boyuta güvenilmez;
okunan boyut da karşılaştırılır.

Macro içerik türü ve vbaProject payload'ı, dosya adı docx olsa da reddedilir.
Şifreli ZIP flag'i PASSWORD_PROTECTED verir. OLE imzası şifreli veya eski DOC
olabileceğinden ENCRYPTED_OR_LEGACY_DOCUMENT ile reddedilir; kesin şifreleme
tespiti yapıldığı iddia edilmez.

Dış ilişki hedefleri indirilmez. Bağlı kaynakların varlığı uyarı üretir.
Embedding/ActiveX dosyaları doğrulama sırasında byte olarak okunabilir; belge
olarak açılmaz, çalıştırılmaz, dışarı yazılmaz veya sonuçta saklanmaz.
Güvenlik ön incelemesi ve tek metin çıkarımı geçişi ayrı sorumluluklardır.

## 9. Metin normalizasyonu

Unicode NFC uygulanır; CRLF/CR, Unicode satır ayırıcıları ve sayfa ayırıcıları
normalleştirilir. Geçersiz kontrol/surrogate karakterleri, BOM ve zero-width-space
kalıntıları temizlenir. Satır içindeki gereksiz boşluklar ve tablar sadeleşir.
En fazla bir boş satır bırakılır; bölüm başlıkları ve paragraf sınırları korunur.

C, C++, C#, .NET, Node.js, React.js, ASP.NET, Python, SQL ve scikit-learn
noktalaması değişmez. İ, ı, ğ, ş, ö, ü, ç ASCII'ye çevrilmez.
Harf küçültme, stemming, çeviri, beceri alias eşlemesi veya hece birleştirme yapılmaz.

## 10. ParsedResume ve CandidateProfile

| Alan | Anlam |
|---|---|
| clean_text | Normalize edilmiş metin; varsayılan repr/JSON'da gizli |
| file_type | Task 03 CVFileType |
| page_count | PDF için gerçek sayfa sayısı; DOCX için None |
| character_count | Normalize clean_text uzunluğundan hesaplanır |
| warnings | Tekilleştirilmiş sabit uyarı kodları |
| extraction_method | pymupdf_blocks veya python_docx_body |
| page_texts | PDF sayfa sınırlarını koruyan gizli tuple; DOCX için boş |

Sonuç raw byte veya dosya adı saklamaz. Varsayılan model_dump, model_dump_json,
repr/str ve dict çıktıları metin içermez. Gerekli güvenilir iç kullanımda
include_sensitive=True context'i desteklenir; loglara yazılmamalıdır.
Character_count hesaplanan bir alandır; tam sonuç tekrar validate edilecekse bu
alan dışarıda bırakılmalıdır. Public metadata JSON'u tam metni yeniden oluşturmaz.

create_candidate_profile doğrudan bellek içi alan erişimiyle dosya türü, clean_text
ve uyarıları taşır. detected_skills, confirmed_skills ve target_roles boş;
years_experience, education_summary, language ve evidence_spans None kalır.
Beceri, rol, eğitim ve korunan özellik çıkarımı yapılmaz. Task 03 privacy contract'ı
değiştirilmedi veya bypass edilmedi.

## 11. Hata ve uyarılar

Bütün beklenen hatalar ResumeParsingError ailesindendir.
UploadValidationError, DocumentParsingError ve ResourceLimitError ile
ayrıştırılabilir. code alanı enum, to_public_dict çıktısı sabit güvenli mesajdır.
UI gelecekte bu kodları Türkçeleştirebilir; ham exception veya traceback göstermemelidir.

Hatalar:
UNSUPPORTED_FILE_TYPE, INVALID_FILENAME, INVALID_INPUT, INVALID_LIMITS,
INPUT_READ_ERROR, FILE_TOO_LARGE, EMPTY_FILE, FILE_FORMAT_MISMATCH,
CORRUPTED_DOCUMENT, PASSWORD_PROTECTED, ENCRYPTED_OR_LEGACY_DOCUMENT,
NO_EXTRACTABLE_TEXT, PAGE_LIMIT_EXCEEDED, RESOURCE_LIMIT_EXCEEDED, UNSAFE_ARCHIVE.

Kurtarılabilir uyarılar:
OCR_REQUIRED, NO_TEXT_ON_PAGE, PARTIAL_TEXT_EXTRACTION, READING_ORDER_HEURISTIC,
LAYOUT_NOT_FULLY_SUPPORTED, PDF_REPAIRED, EMBEDDED_CONTENT_IGNORED,
EXTERNAL_RESOURCES_IGNORED, SPARSE_TEXT, TEXT_ENCODING_ISSUES.

20'den az alfanümerik karakter az metin uyarısı üretir; doğrudan reddedilmez.
Replacement character korunur ama encoding uyarısı eklenir.
Hata mesajlarına CV metni, dosya adı veya byte içeriği konmaz.

## 12. Gizlilik ve kalan riskler

Yükleme, ZIP ve belge açma bellek içindedir. Geçici CV dosyası, CV veritabanı,
profil JSON'u veya analytics aktarımı oluşturulmaz. Parser metin loglamaz.
MuPDF native hata/uyarı görüntülemesi işlem sırasında kilit altında kapatılır,
warning buffer temizlenir ve önceki ayarlar geri yüklenir.

Bu işlem native kütüphaneyi güvenli bir işletim sistemi sandbox'ına dönüştürmez.
Küçük bir PDF'nin karmaşık kaynakları, native açma veya tek sayfa çıkarımı
sırasında limit kontrolünden önce CPU/RAM tüketebilir. Sert CPU/süre/RAM limiti,
native crash izolasyonu ve antivirüs taraması bu görevde yoktur.
Dış kullanıcılara açılırken ayrı worker/process ve işletim sistemi sınırları
ayrıca değerlendirilmelidir.

PyMuPDF ayarları process çapındadır; paket kendi işlemlerini kilitler.
Aynı process'teki bağımsız PyMuPDF çağrıları bu koordinasyona uymalıdır.
Bellekteki kişisel verinin fiziksel olarak sıfırlandığı garanti edilmez.
normalize_text bir anonimleştirici değildir; uygulama özel debug/vars erişiminde
hassas metni açığa çıkarmamalıdır. İlk üç görevin veri ve lisans politikaları korunur.

## 13. Tamamen sentetik kullanım örneği

Bu örnek herhangi bir dosyaya yazmaz ve ağ çağrısı yapmaz:

```python
from io import BytesIO

from docx import Document

from careermatch.parsing import create_candidate_profile, parse_resume

document = Document()
document.add_paragraph("Eğitim")
document.add_paragraph("Bilgisayar Mühendisliği")
document.add_paragraph("C++ C# .NET Python SQL")
buffer = BytesIO()
document.save(buffer)

parsed = parse_resume(buffer.getvalue(), "synthetic.docx")
candidate = create_candidate_profile(parsed)
assert candidate.clean_text == parsed.clean_text
assert candidate.detected_skills == ()
assert candidate.years_experience is None
public_metadata = parsed.model_dump(mode="json")
```

## 14. Kurulum ve doğrulama

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pip check
git diff --check
git status --short
```

Testler sentetik belgeleri bellekte üretir. Türkçe PDF fontu PyMuPDF'nin
paket içindeki fontundan gelir; font veya model indirilmez. Parser testleri
network bağlantısını yasaklayan mevcut fixture'ı kullanır. Gerçek CV okunmaz.
Eksik runtime bağımlılıkları nedeniyle testler sessizce skip edilmez.

## 15. Sonraki görev

Görev 05, taksonomi ve beceri çıkarımıdır. ParsedResume ve CandidateProfile
üzerinden ilerleyebilir; bu çalışmada başlatılmadı.

## 16. Resmî referanslar

- [PyMuPDF metin çıkarımı](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)
- [PyMuPDF Document](https://pymupdf.readthedocs.io/en/latest/document.html)
- [Native mesaj kontrolü](https://pymupdf.readthedocs.io/en/latest/tools.html)
- [python-docx Document ve belge sırası](https://python-docx.readthedocs.io/en/latest/api/document.html)
- [python-docx tablolar](https://python-docx.readthedocs.io/en/latest/api/table.html)
- [lxml parser güvenlik seçenekleri](https://lxml.de/parsing.html)

## 17. Gerçek sonuçlar

Ortam: Python 3.11.9, PyMuPDF 1.28.2, python-docx 1.2.0, lxml 6.1.3.

Kullanılan yorumlayıcı proje içindeki `.venv\Scripts\python.exe` dosyasıydı.

Bağımlılıklar mevcut proje sanal ortamına kuruldu: `python -m pip install "PyMuPDF>=1.24,<2" "python-docx>=1.2,<2"`. lxml python-docx ile kuruldu; üç paket pyproject.toml içinde doğrudan belirtilmiştir.

Komut: `python -m pytest -q`; çıkış: 0.

```text
........................................................................ [ 25%]
........................................................................ [ 50%]
........................................................................ [ 75%]
........................................................................ [100%]
288 passed in 3.43s
```

Komut: `python -m ruff check .`; çıkış: 0.

```text
All checks passed!
```

Komut: `python -m pip check`; çıkış: 0.

```text
No broken requirements found.
```

Önceki 200 test ile 88 yeni parser/normalizasyon/güvenlik senaryosu birlikte geçti. Türkçe ve İngilizce PDF/DOCX, gerçek sentetik şifreli PDF, image-only PDF, iki sütun, kısmi sayfa hatası, ZIP boyut/oran sınırları, DTD/XXE, makro payload, şifreli ZIP flag'i, Windows/NUL arşiv adları, gridSpan ve bellek içi profil dönüşümü denetlendi.

46 Python dosyasında AST/token kontrolü yapıldı; yorum satırı bulunmadı. 3 Python kullanım örneği ağ kapalıyken çalıştırıldı. Git dışlama kuralları, `git diff --check` ve `git status --short` kontrol edildi.

### Sentetik süre ölçümü

Aynı Python process'inde, belge üretimi ve importlar hariç, her format için bir ilk çağrı ve üç ek çağrı ölçüldü. Ağ erişimi engelliydi. PDF 3 sayfa; DOCX 12 paragraf ve 1 tablo içerir, gerçek sayfa sayısı bilinmez. Zamanlar bu makine/örnek içindir; genel performans veya kötü niyetli belgelerde süre garantisi değildir.

| Format | Girdi byte | İlk çağrı ms | Sonraki 3 çağrının medyanı ms |
|---|---:|---:|---:|
| pdf | 2011 | 4.289 | 1.379 |
| docx | 36819 | 43.394 | 43.623 |

### Değişen dosyalar

- `README.md`
- `docs/ARCHITECTURE.md`
- `docs/CV_PARSING.md`
- `pyproject.toml`
- `src/careermatch/parsing/__init__.py`
- `src/careermatch/parsing/docx_parser.py`
- `src/careermatch/parsing/exceptions.py`
- `src/careermatch/parsing/limits.py`
- `src/careermatch/parsing/models.py`
- `src/careermatch/parsing/normalization.py`
- `src/careermatch/parsing/pdf_parser.py`
- `src/careermatch/parsing/service.py`
- `src/careermatch/parsing/validation.py`
- `tests/conftest.py`
- `tests/integration/test_resume_parsing.py`
- `tests/unit/test_docx_parser.py`
- `tests/unit/test_pdf_parser.py`
- `tests/unit/test_resume_validation.py`
- `tests/unit/test_text_normalization.py`

App/CI, önceki veri sözleşmeleri, dataset denetimi ve lisans politikaları değiştirilmedi. main referansı korundu; yeni dal oluşturulmadı. Gerçek CV okunmadı; dataset, ML modeli ve font indirilmedi. Sentetik PDF/DOCX dosyaları diske veya Git'e eklenmedi. Yalnızca sayısal doğrulama/süre sonuçları Git dışında data/processed altında tutuldu. GitHub CI bu oturumda tetiklenmedi.

### Önerilen Git bilgileri

Commit: `feat: implement secure PDF and DOCX resume parsing`.

PR: `Task 04: implement resume parsing and normalization`.

Sonraki bağımlı görev Görev 05 — beceri taksonomisi ve çıkarımı. Başlatılmadı. Commit, push, merge veya dal silme yapılmadı.
