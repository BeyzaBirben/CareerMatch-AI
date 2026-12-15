# Görev 03 — Pydantic veri sözleşmeleri

Tarih: **17 Kasım 2026**. Dal: `feature/data-contracts`.
Python 3.11 ve Pydantic v2 kullanılır. Dataset indirme, CV parsing, beceri
çıkarımı, model eğitimi, sıralama veya HTTP adaptörü bu görevin kapsamında değildir.

## İlan unvanı ve kıdem kanıtı

`SearchFilters.seniority_levels` isteğe bağlı bir dizi olup varsayılanı boştur. `HybridMatch.role_evidence` ve `RecommendationItem.role_evidence` kanonik rol kimliğini, görünen adları ve başlığa dayalı yorum durumunu taşır. `RecommendationItem.seniority` başlık, sağlayıcı etiketi ve yapılandırılmış staj kanıtını ayrı tutar. `known`, `unknown` ve `conflicting` sırasıyla çözümlenmiş, bilinmeyen ve çelişkili kıdemi ifade eder. Sayısal deneyim alt sınırı mevcut gereksinim sözleşmesindedir. [Alan politikaları](REAL_WORLD_ROLE_SENIORITY_VALIDATION.md)

## 1. Amaç ve import arayüzü

Arayüz, sağlayıcılar, servisler, saklama ve değerlendirme aynı doğrulanmış
veri biçimini kullanır. Gerçek datasetin lisans sorunu devam eder; bu modeller
herhangi bir dataset kaynağına bağımlı değildir.

```python
from careermatch.schemas import (
    CandidateProfile,
    CanonicalJob,
    RankedJob,
    SearchFilters,
    ProviderStatus,
)
```

`schemas.py` herkese açık import arayüzüdür. Uygulama ayrıntıları
`contracts/base.py`, `enums.py`, `validation.py`, `identity.py` ve
`models.py` içinde ayrılır. Pydantic artık doğrudan bağımlılık olarak da belirtilir;
zaten kurulu olan v2 kullanılır, ek bir paket indirilmesi gerekmez.

## 2. CandidateProfile

| Alan | Zorunluluk / varsayılan | Anlam |
|---|---|---|
| `profile_id` | Otomatik UUID4 | Oturumdaki profil kimliği |
| `source_file_type` | Zorunlu | pdf veya docx |
| `clean_text` | Zorunlu, boş olamaz | Normalize edilmiş CV metni; hassas |
| `detected_skills` | Boş dizi | Çıkarım servisinin becerileri |
| `confirmed_skills` | Boş dizi | Kullanıcının onayladığı beceriler |
| `target_roles` | Boş dizi | Tercih edilen roller |
| `years_experience` | None | Sonlu, negatif olmayan sayı |
| `education_summary` | None | Eğitim özeti; hassas |
| `language` | None | Dil kodu |
| `extraction_warnings` | Boş dizi | Çıkarım uyarıları; hassas olabilir |
| `evidence_spans` | None | Normalize metne ilişkin başlangıç/bitiş referansları |

Ad, yaş, cinsiyet, milliyet ve benzeri özellikler modelde yoktur. Ek alanlar reddedilir.
Dosya türünde `PDF`, `.pdf`, `DOCX` gibi biçimler küçük harfe normalleştirilir.
Deneyim bilinmiyorsa None kalır; 0 varsayılmaz.

`EvidenceSpan`, `field` (skill/role/experience/education), `start` ve `end`
alanları içerir. Aralık `[start, end)` biçimindedir; start >= 0, end > start
ve end <= len(clean_text) olmalıdır. İndeksler Python Unicode karakter
indeksleridir, byte veya PDF sayfa koordinatı değildir. Üretici önce metni
normalize edip ardından offset oluşturmalıdır.

## 3. CanonicalJob

| Alan | Zorunluluk / varsayılan | Anlam |
|---|---|---|
| `source` | Zorunlu | Genişletilebilir sağlayıcı slug'ı |
| `external_id` | None; URL varsa üretilebilir | Kaynaktaki kimlik |
| `title` | Zorunlu, boş olamaz | İş başlığı |
| `company` | None | Şirket |
| `description` | Boş metin | Normalleştirilmiş açıklama |
| `url` | None; live/cached için zorunlu | HTTP(S) başvuru bağlantısı |
| `location_text` | None | Kaynağın konum ifadesi |
| `country`, `city` | None | Açıkça bilinen konum |
| `work_mode` | unknown | Çalışma biçimi |
| `employment_type` | unknown | İstihdam biçimi |
| `posted_at` | None | Kaynağın gerçek yayın tarihi |
| `updated_at` | None | Kaynağın güncelleme tarihi |
| `fetched_at` | Zorunlu | Kaydın gerçekten alındığı zaman |
| `source_state` | Zorunlu | live/cached/demo/dataset |
| `description_quality` | missing | full/snippet/missing |
| `required_skills`, `preferred_skills` | Boş diziler | Ayrı gereksinim grupları |
| `years_required` | None | Sonlu, negatif olmayan deneyim |
| `language` | None | Dil kodu |

Açıklama boşsa quality missing olmalıdır. Açıklama verilmişse üretici full veya
snippet bilgisini açıkça seçer; model bunun tam ilan içeriği olduğunu tahmin etmez.
Metin NFC ve satır sonları açısından normalize edilir. HTML temizliği yapılmaz;
sağlayıcı adaptörü ileride plain text üretmelidir. Ekrana basarken uygun kaçış gerekir.

Dataset ve demo kayıtları gerçek bağlantı bilinmiyorsa URL'siz temsil edilebilir;
o durumda external_id zorunludur. Live ve cached kayıtlar geçerli bağlantıyı korur.
`source=demo` ve `source=dataset` ayrılmış adları ilgili durumla eşleşmelidir.
Arşivlenmiş bir gerçek sağlayıcının adı korunup source_state dataset yapılabilir.
`is_live_fetched` yalnızca açık live durumu için true olur.

## 4. RankedJob

| Alan | Kural |
|---|---|
| `job` | Zorunlu iç içe CanonicalJob |
| `rank` | Zorunlu, pozitif tam sayı |
| `final_score` | Zorunlu, sonlu 0–1 |
| `semantic_score`, `skill_score`, `experience_score`, `role_score` | None veya sonlu 0–1 |
| `matched_skills` | Eşleşen beceriler |
| `missing_skills` | CV'de tespit edilemeyen gereksinimler |
| `unknown_skills` | Durumu belirsiz gereksinimler |
| `reason_codes` | Büyük harf ASCII makine kodları; varsayılan boş |
| `explanation` | None veya açıklama; debug repr'den çıkarılır |
| `score_interpretation` | Sabit ranking_score_not_hiring_probability |

Üç beceri durumu casefold karşılaştırmasında kesişemez. Eksik beceri, kişinin o
beceriyi kesinlikle bilmediği anlamına gelmez. Semantik skor burada normalize
sonuçtur; negatif ham kosinüs ayrı dönüşüm gerektirir. Açıklama üretimi ve skor
hesaplama bu modelde uygulanmaz. Kaynak ve URL içteki iş modelinde korunur.

## 5. SearchFilters

| Alan | Varsayılan / sınır |
|---|---|
| `keywords` | None; kısa arama terimleri |
| `target_roles` | Boş dizi |
| `city`, `country` | None; konum tahmini yok |
| `remote_only` | false; gerçek bool |
| `work_modes` | None |
| `employment_types` | None |
| `providers` | None; genişletilebilir sağlayıcı slug'ları |
| `max_results` | 10; 1–100 tam sayı |
| `max_age_days` | None veya pozitif tam sayı |

Tekrar filtreler kaldırılır. remote_only true ise work_modes remote olur;
onsite/hybrid/unknown ile çelişen bir seçim reddedilir. Boş opsiyonel filtre
dizileri None olur. Anahtar kelime, rol ve konum terimleri en fazla 120 karakterdir;
e-posta/URL benzeri girdiler reddedilir. Bu kurallar her ismi veya kısa kişisel
metni tanıyamaz. Servisler yalnızca kullanıcının seçtiği rol/beceri filtrelerini
aktarmalıdır; model CV'den sorgu üretmez ve hiçbir sağlayıcıya veri göndermez.

## 6. ProviderStatus

| Alan | Varsayılan / kural |
|---|---|
| `provider` | Zorunlu sağlayıcı slug'ı |
| `status` | Zorunlu durum enum'u |
| `fetched_at` | None veya aware UTC datetime |
| `result_count` | 0; negatif olmayan tam sayı |
| `from_cache` | false; gerçek bool |
| `error_code` | None veya duruma göre sabit kod |
| `message` | Duruma göre sabit güvenli açıklama |

Başarılı, sıfır sonuçlu arama hata değildir. Başarısız canlı yanıt pozitif sonuç
sayısı iddia edemez; cache'den sonuç dönüyorsa hata durumu korunur ve
from_cache true olur. partial_success, success'e dönüştürülmez.
`is_live_response` sadece success + fetched_at mevcut + cache değil koşullarında
true olur; tarih bilinmiyorsa canlı başarı iddiası üretilmez.

Ham exception metni, yanıt gövdesi, request_url, token veya api_key bu modele
konmaz. Serbest sağlayıcı mesajları kabul edilmez; message verilirse üretilen
sabit açıklamayla aynı olmalıdır. from_cache için sabit cache eki vardır.
Sabit mesajlar kasıtlı olarak ayrıntılı hata teşhisi içermez.

## 7. Enum'lar

| Enum | Değerler |
|---|---|
| WorkMode | remote, hybrid, onsite, unknown |
| EmploymentType | full_time, part_time, contract, internship, unknown |
| SourceState | live, cached, demo, dataset |
| DescriptionQuality | full, snippet, missing |
| CVFileType | pdf, docx |
| ProviderStatusCode | success, partial_success, unavailable, authentication_error, rate_limited, error |
| ProviderErrorCode | PARTIAL_RESULTS, PROVIDER_UNAVAILABLE, AUTHENTICATION_FAILED, RATE_LIMITED, UPSTREAM_ERROR |
| EvidenceField | skill, role, experience, education |

Provider isimleri enum değildir; örneğin jooble, greenhouse, lever ve
future-provider kabul edilir. Güvenli slug küçük harf, rakam, alt çizgi veya tire
içerir ve harfle başlar.

## 8. Ortak doğrulama kuralları

Bilinmeyen alanlar reddedilir. Sayı ve bool karışıklığına izin verilmez;
skor/deneyim alanlarında sayısal metinleri adaptörün açıkça çevirmesi gerekir.
NaN ve sonsuzluk kabul edilmez. Boş opsiyonel metinler None olur.

Beceri/rol listeleri NFC, kırpma ve boşluk sadeleştirmesi sonrası casefold ile
tekilleştirilir; ilk yazım korunur. C, C++, C#, .NET ve Go birbirine karıştırılmaz.
Alias eşleme veya beceri çıkarımı yapılmaz. Girdide liste/tuple, JSON'da array
kabul edilir; içeride tuple tutulur. Modeller frozen'dır, doğrulanmış değerler
yerinde değiştirilemez. Güncelleme için tam iç veriden yeni model validate edilir.

Dil kodunda iki/üç harf ve isteğe bağlı iki harfli bölge sözdizimi desteklenir;
en, tr, en-US, tr-TR örneklerdir. ISO kod kataloğu doğrulaması yapılmaz.

## 9. UTC ve tarih ayrımı

Aware datetime nesnesi veya saat dilimi içeren ISO metni kabul edilir.
Naive datetime, tarih-only metin veya epoch sayısı reddedilir. Zamanlar
`astimezone(UTC)` ile dönüştürülür; varsayılan saat dilimi eklenmez.
Hiçbir model datetime.now çağırmaz. Acquisition zamanı üretici tarafından verilir.
posted_at hiçbir zaman updated_at veya fetched_at ile doldurulmaz.
Kaynakların saat hataları nedeniyle kronolojik sıra kendiliğinden düzeltilmez.

## 10. İş kimliği

`job_identity(source, external_id, url=...)` ve `job.identity` aynı kalıcı
sağlayıcı-kimlik birleşimini üretir. Kaynak ve kimlik birlikte anlamlıdır;
farklı sağlayıcılardaki aynı external_id farklı işe karşılık gelir.

Boş kimlikte `stable_url_identifier`, Pydantic tarafından normalize edilen
HTTP(S) URL'nin UTF-8 SHA-256 özetini kullanır. Python hash kullanılmaz.
Başında sıfır bulunan string kimlikler korunur; sağlayıcının negatif olmayan
int kimlikleri string'e çevrilebilir. Query/fragment korunur; takip parametresi
farklılıklarını tekilleştirmek sonraki dedup servisinin işidir.

URL kullanıcı/parola bilgisi ve yaygın gizli query/fragment anahtarları reddedilir.
Bu, özel isimli parametrelerde veya key içeren path'te her olası sırrı tanımaz.
Adaptör, anahtarlı API endpoint'ini değil ilan başvuru bağlantısını vermelidir.
URL doğrulaması bağlantıya ağ isteği yapmaz, linkin açık olduğunu garanti etmez.

## 11. JSON ve dictionary örnekleri

Yalnızca sentetik içerik:

```python
from datetime import UTC, datetime

from careermatch.schemas import CandidateProfile, CanonicalJob

candidate = CandidateProfile(
    source_file_type="pdf",
    clean_text="Sentetik CV. Python ve SQL deneyimi.",
    confirmed_skills=["Python", "SQL"],
    language="tr",
)
public_data = candidate.model_dump(mode="json")
internal_json = candidate.model_dump_json(context={"include_sensitive": True})
restored_candidate = CandidateProfile.model_validate_json(internal_json)

job = CanonicalJob(
    source="dataset",
    external_id="synthetic-001",
    title="Sentetik Python geliştirici",
    fetched_at=datetime(2026, 11, 17, 9, tzinfo=UTC),
    source_state="dataset",
)
job_json = job.model_dump_json()
restored_job = CanonicalJob.model_validate_json(job_json)
```

CandidateProfile'in varsayılan dump/JSON/dict çıktısı sadece profile_id,
source_file_type ve language içerir. Tam içerikle roundtrip için açıkça
include_sensitive=True context'i gerekir. Metadata JSON'u tam profili yeniden
oluşturmaz; required clean_text olmadığı için validation reddeder.
Bu ayrım bilinçli bir veri azaltma kararıdır.

Diğer modellerde model_dump ve model_dump_json bütün sözleşmeyi serileştirir;
model_validate/model_validate_json ile geri okunur. İç içe işler ve UTC tarihleri
korunur. JSON şemaları da model_json_schema ile üretilebilir.

## 12. Dış kaydı dönüştürme örneği

Bu örnek HTTP adaptörü değildir; alan eşlemesini açıkça gösterir:

```python
from datetime import UTC, datetime

from careermatch.schemas import CanonicalJob

record = {
    "id": 42,
    "name": "Synthetic developer",
    "absolute_url": "https://jobs.example.invalid/roles/42",
    "updated_at": "2026-11-16T10:00:00Z",
}
job = CanonicalJob(
    source="future-provider",
    external_id=record["id"],
    title=record["name"],
    url=record["absolute_url"],
    updated_at=record["updated_at"],
    fetched_at=datetime(2026, 11, 17, 9, tzinfo=UTC),
    source_state="live",
)
```

Jooble güncellemesi updated_at olur; yayın tarihi olarak yeniden adlandırılmaz.
Greenhouse/Lever'da alan adlarını adaptör eşler. Dataset URL'siz kalabilir.
Demo fixture'ı açık demo etiketiyle gelir. Hiçbir sağlayıcıya özel HTTP kodu eklenmedi.

## 13. Gizlilik ve hata raporlama

Candidate repr/str, dict ve varsayılan Pydantic serileştirmesi CV metnini,
becerileri, eğitim özetini, rolleri ve çıkarım uyarılarını göstermez.
UUID kişiye bağlanabilen bir pseudonym olabilir; bu çıktı anonimlik garantisi değildir.
include_sensitive=True yalnızca güvenilir bellek içi iş akışında kullanılmalıdır;
loglara veya herkese açık rapora yazılmamalıdır. Model kendiliğinden dosya kaydetmez.

ValidationError mesajları alan yolu ve makine hata türünü korur; input ve context
içeriği çıkarılır, tanınmayan alan adları gizlenir. Metin, errors() ve json()
çıktıları test edilmiştir; model_validate_json bozuk JSON girdisini de gizler.
Bu nedenle ayrıntılı kullanıcı düzeltmesi için güvenli alan/hata türü eşlemesi gerekir.

`model_construct`, `model_copy(update=...)`, doğrudan `__dict__`/vars erişimi,
özel traceback/local-variable loglama ve dış TypeAdapter'ın JSON parse hataları
koruma katmanını aşabilir. Güvenilmeyen veriyi public model_validate API'leriyle
doğrulayın; bütün nested modeller yeniden doğrulanır. Koruma bir PII tanıyıcı,
bellek şifreleme veya her türlü kullanıcı metni için anonimleştirme değildir.
RankedJob açıklaması ve arama terimlerine CV metni kopyalamamak servislerin görevidir.

## 14. Sonraki görevlerle bütünleşme

| Görev | Sözleşmenin kullanımı |
|---|---|
| 04 | Parser text, dosya türü ve uyarılar üretir; CandidateProfile'e dönüştürülür |
| 05–06 | Beceri, kanıt span'ı ve kullanıcı onayı; SearchFilters için seçilmiş rol/beceri |
| 07–09 | Normalize skorlar ve ayrık beceri durumlarıyla RankedJob oluşturulur |
| 10–11 | Sağlayıcı ham alanları CanonicalJob'a eşlenir; güvenli ProviderStatus döner |
| 12 | İş kimliği ve ayrı tarih/source_state alanları saklanır |
| 13 | Filtreler, işler, sıralama sonuçları ve kısmi sağlayıcı hataları birleştirilir |
| 14 | Kamuya uygun profil metadata'sı ve açıklanabilir sonuçlar gösterilir |

Bunların uygulaması bu görevde başlatılmadı. Mevcut dataset lisans kapısı korunur.

## 15. Referanslar ve doğrulama

Pydantic v2 [validator](https://docs.pydantic.dev/latest/concepts/validators/),
[serialization](https://docs.pydantic.dev/latest/concepts/serialization/) ve
[configuration](https://docs.pydantic.dev/latest/api/config/) API'leri esas alınmıştır.
hide_input_in_errors tek başına yapılandırılmış hata çıktısını korumak için
yeterli kabul edilmemiş, ek hata arındırma uygulanmıştır.

### Gerçek kontrol sonuçları

Ortam: Python 3.11.9, Pydantic 2.14.3, pytest 9.2.0, Ruff 0.17.5.

Kullanılan interpreter: `.venv/Scripts/python.exe`.

Komut: `python -m pytest -q`; çıkış: 0.

```text
........................................................................ [ 36%]
........................................................................ [ 72%]
........................................................                 [100%]
200 passed in 1.55s
```

Komut: `python -m ruff check .`; çıkış: 0.

```text
All checks passed!
```

Komut: `python -m pip check`; çıkış: 0.

```text
No broken requirements found.
```

Önceki 68 test ve 132 yeni sözleşme/gizlilik senaryosu birlikte geçmiştir. 32 Python dosyası AST/token kontrolünden geçti; yorum satırı yok. 3 Python belge örneği ağ bağlantıları engellenerek çalıştırıldı. JSON roundtrip örneği doğrulandı. `git diff --check` başarılı.

Değişiklikler yalnızca feature/data-contracts dalındadır. main referansı korunmuştur. App, CI, dataset denetim kodu, lisans politikası ve önceki testler değişmedi. Ham veri, gerçek CV, model veya API anahtarı eklenmedi. Gizli bilgiler ve yerel kontrol çıktıları Git dışında tutuldu. Dataset/model indirme, canlı API isteği ve eğitim yapılmadı. GitHub CI tetiklenmedi.

### Değişen dosyalar

- `docs/ARCHITECTURE.md`
- `docs/DATA_CONTRACTS.md`
- `pyproject.toml`
- `src/careermatch/contracts/__init__.py`
- `src/careermatch/contracts/base.py`
- `src/careermatch/contracts/enums.py`
- `src/careermatch/contracts/identity.py`
- `src/careermatch/contracts/models.py`
- `src/careermatch/contracts/validation.py`
- `src/careermatch/schemas.py`
- `tests/unit/test_schemas.py`

### Önerilen Git bilgileri

Commit: `feat: add Pydantic data contracts and validation`.

PR: `Task 03: implement candidate, job and ranking schemas`.

Bir sonraki bağımlı adım Görev 04 — CV parsing. Başlatılmadı. Commit, push ve merge yapılmadı.

## Yapılandırılmış ilan deneyimi

`JobRequirements.experience` kapsamı, koşul türünü, yıl cinsinden alt ve üst sınırları, kaynak birimini ve tanınan teknoloji adlarını taşır. `minimum_years` ve `experience_scope` mevcut puanlama sözleşmesidir. Kaynak açıklamada kullanılan metin aralığı iç kullanımda kalır. `interpretation_version=bilingual-1` yeni Legacy yorumunu tanımlar. [Kanıt ve sıfır deneyim politikası](REAL_WORLD_REQUIREMENT_EXTRACTION_VALIDATION.md)

## Yeterlilik kanıtı ve sıralama politikası sözleşmesi

`QualificationEvidence` beş kanıt düzeyini (`structured_qualification_evidence`, `limited_qualification_evidence`, `text_and_role_only`, `retrieval_only`, `unscorable`), `positive_signals`, bilinen uyumsuzluklar için `negative_signals`, profilde desteklenmeyen şartlar için `unsupported_signals`, `unassessable_signals` ve eksik bileşenleri taşır; eksik CV kanıtı `negative_signals` içine yazılmaz. `HybridMatch` ve `RecommendationItem`, özgün `final_score` / `relative_score` alanlarını koruyarak `ordering_policy`, `ordering_policy_version`, `ordering_policy_parameters`, `ordering_score`, `legacy_rank` ve `ordering_reasons` ek alanlarını içerir. [Kanıt taksonomisi ve sıralama sözleşmesi](REAL_WORLD_EVIDENCE_AWARE_RANKING_VALIDATION.md)
