# Görev 05 — Beceri taksonomisi, çıkarımı ve kanıt eşleme

Tarih: **17 Kasım 2026**. Dal: `feature/skill-extraction`.
Bu görev deterministik, kural tabanlı açık teknoloji ifadesi çıkarımıdır.
Beceri görülmesi uzmanlık, profesyonel deneyim veya kullanıcı onayı anlamına gelmez.
Model eğitimi, LLM/API, dataset indirme, ranking veya UI eklenmedi.

## 1. Mimari ve kullanım

`src/careermatch/skills/` bağımsız bir pakettir.

| Modül | Sorumluluk |
|---|---|
| taxonomy.py | Sürüm, kategoriler, alias ve örtüşme bütünlüğü |
| normalization.py | Kullanıcı tarafından açıkça verilen alias'ı kanonik ada dönüştürme |
| matching.py | Orijinal metinde sınırlar, uzun eşleşme ve açık örtüşme kuralları |
| context.py | EN/TR liste, teknik kullanım, negasyon, öğrenme ve belirsizlik kuralları |
| evidence.py | Kaynak metne karşı tam span doğrulaması |
| extractor.py | Bütünleştirilmiş çıkarım ve kabul politikası |
| models.py | Tipli, immutable sonuç, mention ve politika |
| service.py | Güvenli CandidateProfile zenginleştirme ve ayrı onay arayüzü |
| evaluation.py | Sadece sentetik, elle etiketli değerlendirme ve toplu metrikler |
| exceptions.py | Hassas girdi içermeyen sabit hata kodları |

```python
from careermatch.skills import SkillExtractor, SkillNormalizer, load_taxonomy

taxonomy = load_taxonomy()
extractor = SkillExtractor(taxonomy)
result = extractor.extract("Skills: JS, Node JS, PostgreSQL")
assert result.detected_skills == ("JavaScript", "Node.js", "PostgreSQL")

normalizer = SkillNormalizer(taxonomy)
assert normalizer.normalize("Postgres") == "PostgreSQL"
```

Yeni bağımlılık yoktur; stdlib ve mevcut Pydantic v2 kullanılır.
Varsayılan yapılandırma kaynak modülün konumundan repo kökündeki
`configs/skills_taxonomy.json` olarak bulunur; çalışma dizinine bağımlı değildir.
Mevcut checkout/editable kurulum desteklenir. Ayrı bir wheel dağıtımında config
ayrıca sağlanmalı ve `load_taxonomy(Path(...))` ile yüklenmelidir.

## 2. Taksonomi tasarımı

Sürüm **1.0.0**. **101 kanonik beceri**, kanonik adlar dahil **211 eşleştirme adı**
vardır; 110'u ek alias veya dil varyantıdır. Bunlar bu projede elle seçilmiş
bakımı yapılabilir bir başlangıç kümesidir; resmî/eksiksiz bir meslek ontolojisi değildir.

| Kategori | Kapsam |
|---|---|
| programming_language | Programlama dilleri |
| web_development | Web ve uygulama framework'leri |
| database | Veritabanları ve sorgu dili |
| data_science | ML, veri araçları ve temel kavramlar |
| devops_cloud | Bulut, sürüm kontrolü, CI/CD ve işletim araçları |
| software_engineering | API, test, mimari ve mesajlaşma |
| mobile_vision | Mobil geliştirme ve görüntü işleme araçları |

Her kayıtta id, name, category, aliases, language_variants bulunur.
restricted_aliases, case_sensitive_aliases, context_terms, nontechnical_followers,
nontechnical_terms ve suppresses, belirsizlik ve örtüşme davranışını açıkça belirtir.

## 3. Doğrulama ve bakım

Dosya en fazla 256 KiB, katalog en fazla 120 kayıt olabilir.
Tekrarlı ID/kanonik ad, boş alias/ad, yanlış tür/kategori/dil, belirsiz alias
sahipliği, bilinmeyen suppression hedefi, döngü ve bildirilmemiş kapsayan
alias örtüşmeleri reddedilir. Unicode case-equivalent çakışmalar da incelenir.

Alias başka alias'a yönlendirilmez; doğrudan tek bir kanonik kayda aittir.
Aynı kayıttaki casefold-eşdeğer alias'lar tekilleştirilir.
Baskılama beceri eşdeğerliği veya beceri çıkarımı değildir; yalnızca aynı
karakter aralığındaki kısa eşleşmenin ayrıca beceri üretmesini önler.

Örneğin React JS, JavaScript'i otomatik eklemez; React Native, React'i;
GitHub Actions, GitHub'ı; SQL Server, SQL'i; Spring Boot, Spring'i ayrıca eklemez.
Metinde bu beceriler ayrı bir konumda açıkça yazılmışsa bağımsız sayılır.
Beklenmeyen kısmi örtüşmeler sessizce birleştirilmez; güvenli yapılandırma hatası verir.

Beceri eklemek için:
1. Sabit, benzersiz ASCII id ve mevcut kategorilerden birini seçin.
2. Kanonik adı aliases içine dahil edin; yalnızca açık eşdeğer yazımları ekleyin.
3. Türkçe/İngilizce varyantları belirtin; ilişkili teknolojileri alias yapmayın.
4. Gündelik sözcükleri restricted_aliases ile kısıtlayın.
5. Örtüşen bileşik adlara gereken suppresses kuralını ekleyin; döngü oluşturmayın.
6. Sentetik pozitif/negatif ve span testleri ekleyip sürümü artırın.
7. Yeni bağımsız değerlendirme örneklerini sürümleyin; eski gold etiketlerini sonuca göre değiştirmeyin.

## 4. Normalizasyon

SkillNormalizer yalnızca katalogda açıkça bulunan isimleri dönüştürür.
JS → JavaScript; NodeJS/Node JS → Node.js; ReactJS → React;
Postgres → PostgreSQL; Sklearn → Scikit-learn örnekleridir.
NFC, boşluk sadeleştirme ve case-insensitive arama uygulanır; kanonik yazım korunur.
C/C++/C#, .NET/ASP.NET, React/React Native, SQL/PostgreSQL ve Git/GitHub ayrıdır.

normalize_many kanonik adları tekilleştirir. Katalog dışı bir isim tahmin edilmez;
UNKNOWN_SKILL verir. Bu arayüz manuel liste normalizasyonudur; otomatik
çıkarımdaki belirsiz bağlam politikasını kullanıcı adına bir onaya dönüştürmez.

## 5. Çıkarım ve sınırlar

SkillExtractor, Task 04'ten gelen NFC clean_text üzerinde çalışır.
Eşleşme doğrudan orijinal dizgide escaped literal regex ile yapılır.
Metnin casefold kopyasında offset üretilmez; regex IGNORECASE indeksleri
orijinal Python Unicode karakter konumlarıdır. Noktalama silinmez.

Alias içindeki yatay boşluklar esnek olabilir; Node  JS tek ifadeye eşleşir.
Paragraflar/yeni satırlar bir alias oluşturmak için birleştirilmez.
Java, JavaScript'in içinde; SQL, SQLAlchemy'nin içinde; Git, GitHub'ın içinde
eşleşmez. C'nin C++/C# içinden çıkarılması engellenir. Versiyonlu C++17 gibi
açık alias'lar katalogdadır. URL/e-posta içindeki teknoloji sözcükleri atlanır.

Aynı skill için örtüşmelerde uzun alias seçilir. Farklı skill için uzunluk tek
başına ilişki kurmaz; katalogda açık baskılama gerekir.
Ayrı konumlardaki tekrarların bütün kanıtları korunur; kanonik sonuç tekilleştirilir.
Sıra kaynak metindeki ilk kabul edilmiş ifadeye göre deterministiktir.

## 6. Türkçe ve İngilizce

Dil beyanı, dil modeli veya çeviri yoktur.
Technical Skills, Skills, Technologies, Tools, Teknik Yetenekler,
Teknik Beceriler ve Kullanılan Teknolojiler liste bağlamını destekler.
Projects/Experience/Education ve Projeler/Deneyim/Eğitim gibi başlıklar bölüm
geçişini belirler; her deneyim paragrafı otomatik bir beceri listesi sayılmaz.

Örnek EN: I developed backend APIs using Python, FastAPI and PostgreSQL.
Sonuç: Python, FastAPI, PostgreSQL.

Örnek TR: Python ve FastAPI kullanarak REST API geliştirdim.
PostgreSQL veritabanı ve Docker ile çalıştım.
Sonuç: Python, FastAPI, REST API, PostgreSQL, Docker.

Makine Öğrenmesi, Derin Öğrenme, Doğal Dil İşleme, Veri Analizi ve Birim Testleri
gibi terimler açık taksonomi varyantlarıdır. Türkçe karakterler korunur.
Her olası Türkçe ek, yazım hatası ve morfolojik varyasyon desteklenmez.

## 7. Belirsiz teknoloji adları

Go, React, C, R ve diğer işaretli gündelik adlar teknik bağlam ister.
Katalogdaki teknik bağlam sözcükleri, açık kullanım fiili veya yalnızca
alias'lardan oluşan beceri listesi olumlu sinyaldir.

Go to work, react quickly ve the letter R gibi örnekler otomatik beceri olmaz.
C/R kısa alias'larında büyük harf şartı vardır; tam C dili/R language alias'ları
ayrı kurallarla eşleşebilir. Normalizer'a açık manuel r girdisi vermek farklıdır.

Liste başlığının altında olmak tek başına yeterli değildir: kalan metin
bilinmeyen anlatı sözcükleri içeriyorsa salt teknik liste sayılmaz.
Bu kurallar precision önceliklidir; daha örtük teknik ifadeler kaçabilir.

## 8. Bağlam ve kabul politikası

Mention durumları: positive, negated, learning, ambiguous.
Makine rule_id her kararın hangi kuraldan geldiğini gösterir.
Olasılık veya istatistiksel confidence üretilmez.

Öncelik:
1. Desteklenen açık negasyon → negated.
2. Öğrenme/ilgi/istek sözcükleri → learning.
3. Belirsizlik ifadesi/soru işareti → ambiguous.
4. Kısıtlı alias için gündelik kullanım engeli → ambiguous.
5. Teknik liste/kullanım bağlamı → positive.
6. Kısıtlı alias ve yetersiz bağlam → ambiguous.
7. Diğer açık alias'lar varsayılan politikada positive.

I have no experience with Docker ve Docker deneyimim yok negatif;
learning Kubernetes, Rust öğrenmek istiyorum öğrenme/istek;
maybe Docker veya Docker? belirsizdir. not only özel olarak negasyon sayılmaz.
Noktalama, yeni satır ve but/ama gibi karşıtlıklar bağlamı sınırlar.
İncelenen pencere eşleşmenin her yanında en fazla 100 karakterdir.

Varsayılan detected_skills sadece positive içindir. Aynı beceride hem positive
hem negated varsa kayıtlar saklanır, CONFLICTING_SKILL_MENTIONS eklenir ve beceri
otomatik listeye alınmaz. Learning tek başına otomatik listeye girmez.
Beceri tespiti hiçbir zaman confirmed_skills anlamına gelmez.

```python
from careermatch.skills import ExtractionPolicy, SkillExtractor

strict = SkillExtractor(policy=ExtractionPolicy(require_explicit_usage=True))
assert strict.extract("Python appears here.").detected_skills == ()
assert strict.extract("Skills: Python").detected_skills == ("Python",)
```

require_explicit_usage=True, teknik kullanım/liste dışındaki açık ama bağlamsız
uzun alias'ları da ambiguous yapar. Negatif/öğrenme durumlarını olumluya çeviren
bir politika yoktur. Varsayılan 200.000 karakter ve 2.000 ham alias eşleşmesi
bütçesi vardır; üst yapılandırmalar 1.000.000 karakter ve 10.000 eşleşmedir.
Limit aşımında sessiz kesme yerine RESOURCE_LIMIT_EXCEEDED döner.

## 9. Kanıt ve sonuç

SkillMention; skill_id, name, category, matched_expression, EvidenceSpan,
status, rule_id ve extraction_method=taxonomy_regex_v1 taşır.
EvidenceSpan Task 03'teki modeldir: field=skill ve [start, end).

clean_text[start:end] tam olarak matched_expression olmalıdır.
Node  JS içindeki iki boşluk bile kanıt ifadesinde korunur.
Task 04 metni yeniden dönüştürülmez. NFC olmayan metin TEXT_NOT_NFC ile reddedilir;
önce parser normalizasyonu yapılıp aynı metin saklanmalıdır.

Sonuç bütün tekrarları ve belirsiz/negatif kayıtları tutar; kaynak CV'nin
tamamını veya cümle çevresini saklamaz. Varsayılan repr/JSON/dump çıktısı
matched_expression'ı göstermez; güvenilir iç erişim için alan veya
include_sensitive=True context'i kullanılabilir. Tam metin loglanmaz.

## 10. CandidateProfile ve manuel onay

```python
from careermatch.schemas import CandidateProfile
from careermatch.skills import confirm_candidate_skills, enrich_candidate_skills

original = CandidateProfile(
    source_file_type="pdf",
    clean_text="Skills: Python, Docker",
    confirmed_skills=["ManualTool"],
)
enriched = enrich_candidate_skills(original)
assert enriched.profile_id == original.profile_id
assert enriched.clean_text == original.clean_text
assert enriched.detected_skills == ("Python", "Docker")
assert enriched.confirmed_skills == ("ManualTool",)

confirmed = confirm_candidate_skills(enriched, ["JS", "ManualTool"])
assert confirmed.confirmed_skills == ("JS", "ManualTool")
```

Servis mevcut frozen profili değiştirmez. Tüm alanlar güvenli bellek içi getattr
erişimiyle alınır ve yeni profil model_validate ile doğrulanır.
Varsayılan public model_dump ile eksik profil yeniden kurulmaz; model_construct
ve unchecked model_copy(update=...) kullanılmaz.

Kimlik, metin, kullanıcı onayları, rol, deneyim, eğitim, dil ve eski uyarılar
korunur. Pozitif kabul edilmiş skill span'ları eski kanıtlarla birleştirilir ve
tekilleştirilir. Eski kanıtın korunması yeni bir otomatik beceri iddiası değildir.
Tekrarlanan zenginleştirme aynı sonucu verir.

Manuel onay arayüzü sadece açıkça verilen yeni onay listesini değiştirir.
JS otomatik olarak JavaScript'e çevrilmez; istenirse kullanıcı eyleminden önce
SkillNormalizer açıkça kullanılabilir. Katalog dışı manuel beceriler silinmez.
Beceri, uzmanlık yılı, eğitim, hedef rol veya korunan özellik çıkarımı yapılmaz.

## 11. İş ilanlarıyla gelecekte kullanım

Aynı extractor ilan metnine uygulanabilir. Bir teknolojinin görülmesi required
veya preferred olduğu anlamına gelmez; şirket tanıtımı ve isteğe bağlı avantajlar
da teknoloji içerebilir. Bu görev CanonicalJob gereksinim alanlarını doldurmaz,
sağlayıcıya özel parser veya skorlayıcı eklemez.
Gelecek servisler bağlam/mention kanıtını ayrı gereksinim kurallarıyla incelemelidir.

## 12. Gizlilik ve hata sınırları

Servis ağ, dosyaya profil yazma, log, telemetry veya analytics çağrısı yapmaz.
Yalnızca yerel, geliştirici tarafından bakımı yapılan taksonomi okunur.
Becerilerin kanonik adları, ID'ler, sayılar ve güvenli durumlar tanı için kullanılabilir;
CV cümlesi ve matched_expression loglanmamalıdır.

Hatalar: INVALID_TAXONOMY, TAXONOMY_UNAVAILABLE, UNKNOWN_SKILL, INVALID_TEXT,
TEXT_NOT_NFC, RESOURCE_LIMIT_EXCEEDED, INVALID_EVIDENCE, INVALID_POLICY.
Mesajlar ham CV, dosya içeriği veya bilinmeyen alias değerini içermez.
Taksonomi Pydantic hataları güvenli sabit TaxonomyError'a çevrilir.
Mevcut CandidateProfile public privacy davranışı değiştirilmez.

Bu bir PII tanıyıcı veya anonimleştirici değildir; doğrudan private alanlara,
vars/__dict__ veya özel debug loglarına erişen uygulama kodu yine sorumludur.

## 13. Bilinen sınırlamalar

Kurallar genel doğal dil anlama değildir. Uzun mesafeli negasyon, karmaşık bağlaç,
ironi, farklı sözcük sırası, yalnızca unvanla ima edilen beceri, yazım hatası ve
katalog dışı teknolojiler kaçabilir. Aynı 100 karakterlik bağlamdaki birden çok
beceri yanlış bağlam paylaşabilir. Gündelik bir teknoloji adına yakın kullanım
fiili de yanıltabilir; örneğin hayvan bağlamındaki Pandas için bütün anlamlar çözülmez.

C/R case kuralı ve React için teknik ipucu gereksinimi bazı gerçek teknik
ifadeleri özellikle kaçırır. Her mention çalışma tecrübesinin kanıtı değildir.
Örtük bağlantılar, örneğin PostgreSQL'den SQL, otomatik üretilmez.
Profilde kullanıcı onayı gerekliliği devam eder.

## 14. Sentetik değerlendirme yöntemi

tests/fixtures/skills/evaluation.json, tamamı elle etiketlenmiş 36 yapay örnektir.
20 development örneği kurallarla ilişkili regresyon kümesidir.
16 held_out örneği, son değerlendirme öncesi SHA-256 ile sabitlenmiş stres alt kümesidir.
Aynı geliştirici tarafından hazırlanmıştır; bağımsız, kör veya gerçek CV
genelleme testi değildir. Sonuçlara bakarak stres etiketleri veya çıkarım
kuralları değiştirilmemiştir.

Gold hedef yalnızca olumlu açık kanonik beceridir; negated/learning/ambiguous
ifadeler hedef listede değildir. Her örnekte kanonik skill ID kümeleri
karşılaştırılır. TP/FP/FN örnek-skill çifti düzeyinde toplanır.
Precision=TP/(TP+FP), recall=TP/(TP+FN), F1=2PR/(P+R).
Payda sıfırsa metrik sıfırdır. Metrikler micro'dur; metin span F1'ı veya gerçek
aday beceri doğruluğu ölçülmez. Hata raporu metin değil case ID ve skill ID içerir.

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_skills.py
```

Çıktı data/processed/skill_evaluation/report.json altında Git dışında kalır.
Bu konum dışına yazma reddedilir. Import/test sırasında otomatik değerlendirme
veya indirme yoktur. Taksonomiye göre elle etiketlenen küçük örnekler yüksek skor
verse bile katalog kapsamının gerçek dünyada yeterli olduğunu kanıtlamaz.

## 15. Testler ve yeniden üretim

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pip check
git diff --check
git status --short
```

Testler taksonomi hatalarını, alias'ları, iki dili, bağlam durumlarını,
punctuation/substring karşı örneklerini, NFC/Unicode span'larını, resource limitlerini,
PDF/DOCX → profil → beceri akışını ve gizli çıktı davranışını kapsar.
Mevcut ağ yasaklayan fixture kullanılır; yalnızca sentetik içerik vardır.

## 16. Sonraki bağımlı görev

Görev 06, aday profili ve sorgu planlamadır. detected_skills ve kullanıcı
confirmed_skills ayrımı korunmalı; sağlayıcılara CV metni değil seçilmiş rol/beceri
filtreleri aktarılmalıdır. Bu görevde sorgu planlama başlatılmadı.

## 17. Gerçek sonuçlar ve değişen dosyalar

Çalıştırma ortamı: Python 3.11.9. Interpreter: `C:\Users\Beyza\Desktop\CareerMatch-AI\CareerMatch-AI\.venv\Scripts\python.exe`. Yeni bağımlılık kurulmadı.

Taksonomi sürümü 1.0.0: 101 kanonik beceri, 211 eşleştirme adı (kanonik adlar dahil).

| Kategori | Beceri sayısı |
|---|---:|
| data_science | 18 |
| database | 11 |
| devops_cloud | 17 |
| mobile_vision | 6 |
| programming_language | 18 |
| software_engineering | 14 |
| web_development | 17 |

### Gerçek test sonuçları

Komut: `python -m pytest -q`; çıkış: 0.

```text
........................................................................ [ 18%]
........................................................................ [ 37%]
........................................................................ [ 56%]
........................................................................ [ 75%]
........................................................................ [ 94%]
......................                                                   [100%]
382 passed in 5.14s
```

Komut: `python -m ruff check .`; çıkış: 0.

```text
All checks passed!
```

Komut: `python -m pip check`; çıkış: 0.

```text
No broken requirements found.
```

Önceki 288 test ile 94 yeni test senaryosu birlikte geçti. 65 Python dosyasında AST/token kontrolü yapıldı; yorum satırı yok. 3 belge örneği ağ kapalıyken çalıştırıldı. `git diff --check`, Git dışlama kuralları ve `git status --short` doğrulandı.

### Gerçek sentetik metrikler

Komut: `python scripts/evaluate_skills.py`, çıkış 0.

| Küme | Örnek | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| development | 20 | 34 | 0 | 0 | 1.000000 | 1.000000 | 1.000000 |
| held_out | 16 | 25 | 0 | 2 | 1.000000 | 0.925926 | 0.961538 |

İki kümede de ölçülen FP=0'dır; bu gerçek dünyada sıfır yanlış pozitif garantisi değildir. Stres kümesinde iki FN: held_short_languages → r; held_react_noun → react. İlkinde dolaylı R bilgisi, ikincisinde teknik ipucu taşımayan React kullanımı konservatif bağlam kuralları nedeniyle ambiguous kaldı. Etiketler veya kurallar bu sonuçları yükseltmek için değiştirilmedi.

Sabit değerlendirme SHA-256: `007d981ebc54d914f264cf04f16ce22f28700d4ac17b61212f9c02c1a7e1de4f`.

### Sentetik süre ölçümü

2020 karakter ve 120 mention içeren yapay CV üzerinde 5 ayrı extract çağrısı; medyan 12.199 ms. Taksonomi doğrulaması/engine hazırlığı ayrı olarak 33.083 ms. Ağ kapalıydı; metin üretilmesi süreye dahil değildir. Bu tek makine/örnek ölçümüdür, genel hız veya kötü niyetli girdi için süre garantisi değildir.

### Değişen dosyalar

- `configs/skills_taxonomy.json`
- `docs/ARCHITECTURE.md`
- `docs/SKILL_EXTRACTION.md`
- `scripts/evaluate_skills.py`
- `src/careermatch/skills/__init__.py`
- `src/careermatch/skills/context.py`
- `src/careermatch/skills/evaluation.py`
- `src/careermatch/skills/evidence.py`
- `src/careermatch/skills/exceptions.py`
- `src/careermatch/skills/extractor.py`
- `src/careermatch/skills/matching.py`
- `src/careermatch/skills/models.py`
- `src/careermatch/skills/normalization.py`
- `src/careermatch/skills/service.py`
- `src/careermatch/skills/taxonomy.py`
- `tests/fixtures/skills/README.md`
- `tests/fixtures/skills/evaluation.json`
- `tests/integration/test_skill_pipeline.py`
- `tests/unit/test_skill_context.py`
- `tests/unit/test_skill_evaluation.py`
- `tests/unit/test_skill_evidence.py`
- `tests/unit/test_skill_extraction.py`
- `tests/unit/test_skill_normalization.py`
- `tests/unit/test_skill_taxonomy.py`

Mevcut parser, veri sözleşmeleri, UI/CI ve bağımlılık dosyaları değişmedi. main referansı korundu; yeni dal oluşturulmadı. Gerçek CV, dataset veya model indirilmedi/eklenmedi; sır veya API anahtarı eklenmedi. Tam metin/profil kaydedilmedi; sayısal değerlendirme ve süre sonuçları Git dışında data/processed altında tutuldu. GitHub CI bu oturumda tetiklenmedi.

### Önerilen Git bilgileri

Commit: `feat: implement multilingual skill taxonomy and extraction`.

PR: `Task 05: implement skill taxonomy, normalization and evidence extraction`.

Sonraki bağımlı görev Görev 06 — aday profili ve sorgu planlama. Başlatılmadı. Commit, push, merge veya dal silme yapılmadı.
