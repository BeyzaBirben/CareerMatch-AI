# Aday profili ve iş arama sorgusu planlama

## Amaç ve kapsam

Task 06, becerilerle zenginleştirilmiş bir CandidateProfile'dan arama için
azaltılmış bir profil ve sağlayıcıdan bağımsız JobSearchPlan üretir.
Streamlit, HTTP, veri tabanı, LLM, TF-IDF, embedding ve ilan sıralaması içermez.
Veri veya model indirmez. İş araması yürütmez.

## Mimari ve public arayüz

| Modül | Sorumluluk |
|---|---|
| `models.py` | Donmuş Pydantic sözleşmeleri, onaylar, durumlar ve sınırlar |
| `role_catalog.py` | Yerel sürümlü rol kataloğu, ilişkiler ve beceri referansları |
| `role_suggester.py` | Deterministik beceri örtüşmesi ve grup kanıtları |
| `profile.py` | Profil azaltma, tercih önceliği ve açık rol onayı |
| `filters.py`, `validation.py` | Kontrollü anahtar kelimeler ve konum doğrulama |
| `query_builder.py` | Kısa sorgular ve dışa aktarım doğrulaması |
| `query_optimizer.py` | Geniş sorguları koruyan bütçe, tekilleştirme ve öncelik |
| `service.py` | Yeniden kullanılabilir QueryPlanner ve plan_candidate_search |
| `exceptions.py` | Girdi içermeyen sabit hata kodları ve mesajları |

Public import noktası `careermatch.planning` paketidir. QueryPlanner taksonomiyi
ve kataloğu bir kez yükleyerek birden fazla profil için yeniden kullanabilir.
Bağımsız prepare_search_profile, suggest_roles, approve_roles, build_search_plan
ve discovery_payload fonksiyonları da kullanılabilir.

## CandidateSearchProfile

Profilde yalnızca şu bilgiler bulunur:

- Yerel profile_id; varsayılan dict/JSON ve repr'dan çıkarılır.
- confirmed_skill_ids, detected_skill_ids, accepted_detected_skill_ids,
  excluded_skill_ids ve ayrıca onaylanmış keyword_skill_ids.
- selected_roles ve her seçimin kaynağı; profile_role_ids, rejected_role_ids,
  suggested_roles.
- İsteğe bağlı years_experience; yalnızca mevcut değeri korunur, dışa aktarılmaz.
- Yeniden kullanılan SearchFilters; query_language ve açık seniority tercihi.
- taxonomy_version, role_catalog_version ve sabit uyarı kodları.

CV metni, dosya baytları, ad, iletişim bilgileri, eğitim özeti ve kanıt metinleri
bu modele kopyalanmaz. UUID ve deneyim alanları dışa aktarılmadığı için varsayılan
JSON, yerel profilin tam yeniden oluşturulması veya kalıcı saklanması için değildir.
Özgün CandidateProfile değiştirilmez; gizli serileştirme context'i kullanılmaz.

## Rol kataloğu

`configs/job_roles.json` sürüm 1.0.0, taksonomi 1.0.0'a bağlı 25 rol içerir.

| Kategori | Rol sayısı |
|---|---:|
| backend | 4 |
| frontend | 2 |
| fullstack | 1 |
| general | 1 |
| mobile | 5 |
| data | 3 |
| ai | 4 |
| infrastructure | 3 |
| quality | 1 |
| database | 1 |

Her rolün sabit kimliği, sürümü, İngilizce ve isteğe bağlı Türkçe başlığı,
başlık varyantları, core_groups, supporting_skills, related_roles,
equivalent_to ve açıklama kodları vardır. Mevcut 101 becerinin kimlikleri kullanılır.
Güvenlik odaklı yeterli sinyal bulunmadığı için bu sürüme Cybersecurity Analyst eklenmedi.

Katalog en çok 30 rol ve 256 KiB dosya boyutuyla sınırlıdır. Tekrarlanan kimlikler,
başlıklar/varyantlar, boş başlıklar, geçersiz kategoriler, bilinmeyen beceri ve
ilişkiler, farklı sürümler, yinelenen gruplar ve core/support çakışmaları reddedilir.
related_roles simetrik bir ilişkilendirme grafiğidir; bu grafikte çevrim normaldir.
equivalent_to yönlü, çevrimsiz olmalı ve aynı kategori/core gruplarına bağlanmalıdır.
İlişkili olmak eşdeğer olmak anlamına gelmez. Varsayılan katalog ayrı rolleri
eşdeğer saymaz; aynı rolün EN/TR varyantları zaten ortak kimliğe çözülür.
Dosya yolları veya ham içerik hata mesajına eklenmez.

## Rol önerme kuralları

Bir rol için bütün core gruplarında en az bir beceri gözlenmelidir.
Bir grubun içindeki teknolojiler alternatiflerdir; bütün teknolojiler birlikte aranmaz.
Örneğin backend rolünde bir web/backend çatısı ile bir programlama dili yeterli
çekirdek sinyali oluşturur. Destekleyici beceriler tek başına rol önermez.

Çekirdek koşul karşılandığında:

`rule_score = 0.8 + 0.2 × eşleşen_destek_becerileri / katalogdaki_destek_becerileri`

Destek listesi boşsa destek oranı sıfırdır. Sonuç altı ondalığa yuvarlanır.
Aynı gruba daha fazla alternatif eklenmesi çekirdek skoru artırmaz.
Her öneri eşleşen grup ve destek becerilerinin kimliklerini içerir. Yeterlilik,
işe alınma olasılığı veya eğitilmiş model skoru iddia edilmez.
Sıralama azalan skor, eşitlikte rol kimliğiyle yapılır. Varsayılan öneri sınırı
3, yapılandırılabilir üst sınır 5'tir; reddedilen roller çıkarılır.
Toplam öneri sınırı nedeniyle bütün olası meslekler listelenmeyebilir.

Kıdem, deneyim yılı, eğitim, ücret veya konum becerilerden çıkarılmaz.
Bilinen deneyim yılı da kıdem etiketine dönüştürülmez.

## Beceri onayı ve tercih önceliği

Mevcut confirmed_skills taksonomi alias'larına göre normalize edilir.
Detected beceriler ayrı kalır; önerilerde yer alabilir, ancak sorguya otomatik girmez.
accepted_detected_skills açık alt küme onayıdır. use_detected_skills=True bütün
mevcut tespitleri açıkça kabul eder; ayrıca alt küme verilirse alt küme önceliklidir.
additional_confirmed_skills açık elle eklemedir; özgün aday profiline yazılmaz.
excluded_skills hem öneri hem sorgu sinyallerinden çıkarılır.
Aynı beceriyi dışlayıp eklemek/kabul etmek veya bilinmeyen beceriyi yeni onay
olarak sunmak geçersizdir. Eski profildeki bilinmeyen manuel beceriler güvenli bir
uyarıyla atlanır; bu sözcükler plana taşınmaz.

Rol kaynakları ayrı tutulur:

1. SearchPreferences.selected_roles, giriş sırası korunarak öncelik alır.
2. SearchFilters.target_roles ve onaylanan kontrollü rol anahtar kelimeleri eklenir.
3. Bu kaynaklardan seçim yoksa CandidateProfile.target_roles tercihleri kullanılır.
4. Beceri önerileri seçime dönüşmez. approve_roles, mevcut öneriyi açık onayla
   approved_suggestion kaynağıyla ekler. Yeni manuel rol için selected_roles kullanılır.

Eşdeğer varyantlar tek kimliğe iner; ilk kaynak korunur.
Reddedilen roller önerilerden ve eski profil tercihlerinin etkin seçiminden çıkarılır.
Aynı yeni rolü hem seçmek hem reddetmek geçersizdir.
Açıkça seçilen Data Analyst, backend becerileri nedeniyle değiştirilmez.
Çekirdek sinyaller eksikse yalnızca bilgilendirici bir uyarı eklenir.

## Sorgu üretme ve öncelik

Her seçili rol için bir geniş başlık sorgusu hazırlanır. Ayrıca uygun olduğunda
onaylı tek bir beceriyi ekleyen en çok bir özel sorgu hazırlanır.
Aynı başlıkta zaten bulunan Python gibi bir beceri tekrar yazılmaz.
Çekirdek beceri destekleyici beceriden önce gelir; aynı düzeyde onaylı anahtar
kelimeler, confirmed ve accepted_detected sırası kullanılır.
İlgisiz bir beceri, rol başlığına eklenmez.

Varsayılan bütçe bütün plan için 3 sorgudur; geçerli aralık 1–5'tir.
Önce kullanıcı sırasındaki rollerin geniş sorgularına bütçe ayrılır, kalan
bütçe özel sorgulara verilir. Son çıktı rol sırasını korur; aynı rolün özel
sorgusu geniş sorgusundan önce gelir. Priority değerleri 1'den başlar.
Bütçe rollerin sayısından küçükse ilk rollerin geniş sorguları tutulur ve
QUERY_LIMIT_REACHED uyarısı döner. Kullanılabilir sorgu sayısı düşükse liste doldurulmaz.

Tekilleştirme anahtarı kanonik rol, sorgu türü, beceri kimliği, dil ve açık kıdemdir.
Yalnızca katalogdaki açık eşdeğerlik ilişkileri farklı kimlikleri birleştirir.
Backend Developer ve Python Developer gibi ilişkili roller ayrı kalır.

Varsayılan ifade uzunluğu 100 karakterdir; sınır 30–120 arasında ayarlanabilir.
Uymayan ifadeler çıkarılır; seçilen roller için hiçbir sorgu sığmazsa INVALID_PLANNING_LIMITS
döner. Sabit EXPLICIT_ROLE, CORE_SKILL_QUERY, SUPPORTING_SKILL_QUERY,
BROAD_DISCOVERY gibi neden kodları kullanılır.

## Filtreler, EN/TR ve eksik durumlar

SearchFilters sözleşmesi şehir, ülke, remote_only, work_modes, employment_types,
providers, max_results ve max_age_days alanlarıyla yeniden kullanılır.
Remote-only yalnızca remote moduyla tutarlıdır. Sayısal sınırlar Task 03'ten gelir.
Tercih ve ayrı filters parametresi birlikte verilirse aynı olmalıdır.
build_search_plan'a sonradan farklı filtre verilerek onay süreci atlanamaz;
yeni tercihler prepare aşamasından geçirilmelidir.

Şehir/ülke yalnızca açık konum alanlarından alınır; CV adresi okunmaz.
Uzun, sayı/iletişim/adres göstergesi içeren konumlar reddedilir. Bu kontrol bir
şehir kayıt sistemi veya kapsamlı kişisel veri sınıflandırıcısı değildir.
Gelecek UI, konumları kontrollü seçimden sağlamalıdır.

Anahtar kelimeler varsayılan olarak atılır ve KEYWORDS_REQUIRE_APPROVAL döner.
approve_keywords=True durumunda her terim tam olarak katalog rolü veya bilinen
beceriye çözülmelidir; cümleler ve kişisel serbest metin reddedilir.
Beceri anahtar kelimeleri kanonik isimle korunur; rol anahtar kelimeleri seçime dönüşür.
Bütün becerilerin sorguya eklenmesi gerekmez.

query_language yalnızca açık en/tr tercihidir; CV dilinden türetilmez.
Türkçe başlık yoksa İngilizce başlık korunur. Kıdem yalnızca junior, mid, senior,
lead, principal, internship açık tercihlerinden üretilir.

| Durum | Davranış |
|---|---|
| ready | Açık rol tercihi ve en az bir kontrollü sorgu |
| needs_role_selection | Öneriler var, rol onayı yok, sorgular boş |
| insufficient_information | Seçili rol ve yeterli öneri sinyali yok |
| invalid_preferences | Çelişen veya desteklenmeyen yeni tercihler; sorgular ve filtreler temiz |

Beceri bulunmasa da açık rol seçimi geniş sorgu üretebilir; yeterlilik iddiası yoktur.
Alt düzey fonksiyonlar güvenli PlanningError üretir; QueryPlanner.plan tercih
hatalarını invalid_preferences durumuna dönüştürür. Bozuk katalog veya geçersiz
CandidateProfile sessizce eksik bilgi durumuna çevrilmez.

### İlan kıdemi tercihi

`SearchFilters.seniority_levels`, adayın onayladığı isteğe bağlı ilan havuzu filtresidir. Boş seçim bütün kıdem durumlarını kapsar. `unknown` yalnızca çözümlenemeyen kıdemi dahil eder. Çelişkili kanıt, etkin bir kıdem filtresinde dışarıda kalır. Sorgu ifadesine kıdem ekleyen mevcut `SearchPreferences.seniority` seçeneğinin işlevi ayrıdır. İlan havuzu tercihi sorgu terimi üretmez ve aday deneyiminden türetilmez. [Rol ve kıdem doğrulaması](REAL_WORLD_ROLE_SENIORITY_VALIDATION.md)

## Gizlilik ve sağlayıcı sınırı

JobSearchPlan içinde CandidateProfile veya CandidateSearchProfile yer almaz.
UUID, deneyim, CV metni, kişi adı, e-posta, telefon ve eğitim bilgisi bu plana kopyalanmaz.
Öneri kanıtları yalnızca teknik beceri kimlikleridir; CV alıntısı içermez.
Planlama kodu girdi, CV veya tercihleri loglamaz.

`plan.to_discovery_payload()` veya `discovery_payload(plan)` yalnızca ready planlar
için kullanılmalıdır. Bu sınır modelleri tekrar doğrular; sürüm, rol/alias, beceri,
tam kontrollü ifade, açıklama kodu ve filtreleri kontrol eder. model_copy ile
doğrulama atlanarak değiştirilmiş metinler kabul edilmez.
Çıktıda yalnızca queries ve filters bulunur; yerel öneri listesi de çıkarılır.
Özel katalog kullanan uygulama discovery_payload'a aynı katalog ve taksonomiyi vermelidir.

Bu yapı sağlayıcıya özgü HTTP parametreleri değildir ve ağ isteği yapmaz.
PROVIDER_CAPABILITIES_UNVERIFIED, yeteneklerin henüz doğrulanmadığını bildirir.
Gelecek adaptörler kimlik doğrulama, istek eşlemesi, pagination, kota,
tarih/konum/çalışma modu desteği ve sonuçları yerelde filtrelemekten sorumludur.
Remote-only veya ülke kısıtı uygulanamıyorsa bunu bildirmelidir; sessizce
küresel/onsite aramaya dönüştüremez.

Pydantic onayı bir kullanıcı kimlik doğrulama mekanizması değildir. Gelecek servis/UI,
onay eylemlerinin doğru kullanıcı oturumundan geldiğini sağlamalıdır.
Serbest kişisel metni bu modellerin alanlarına elle yerleştirmek için public
model kurucuları bir aktarım izni değildir; kontrollü hazırlama ve aktarım sınırı kullanılmalıdır.

## Kullanım ve sentetik örnekler

```python
from careermatch.planning import QueryPlanner, SearchPreferences, approve_roles
from careermatch.schemas import CandidateProfile, SearchFilters

candidate = CandidateProfile(
    source_file_type="pdf",
    clean_text="Technical Skills\nPython, FastAPI, PostgreSQL, Docker",
    detected_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
)
planner = QueryPlanner()
profile = planner.prepare(
    candidate,
    SearchPreferences(
        accepted_detected_skills=["Python", "FastAPI"],
        query_language="tr",
        filters=SearchFilters(country="Türkiye", remote_only=True),
    ),
)
provisional = planner.build(profile)
approved = approve_roles(
    profile,
    ["Backend Geliştirici"],
    role_catalog=planner.role_catalog,
    taxonomy=planner.taxonomy,
)
plan = planner.build(approved)
payload = plan.to_discovery_payload()
```

provisional.status needs_role_selection, queries boş olur. Onaydan sonra TR
ifadeleri Python Backend Geliştirici ve Backend Geliştirici olur.
Aynı onaylı beceriler ve query_language="en" ile Python Backend Developer ve
Backend Developer üretilir. Ülke Türkiye, remote_only=True korunur; CV konumu okunmaz.

Hazır zenginleştirilmiş CandidateProfile için plan_candidate_search veya
QueryPlanner.plan mevcut detected/confirmed sonuçlarını kullanır.
refresh_skills=True açıkça istenirse yalnızca Task 05 çıkarımı yeniden çalıştırılır;
belge yeniden parse edilmez.

## Doğrulama sonuçları

Python 3.11.9, mevcut .venv, sentetik veri ve çevrimdışı ağ engelleme fixture'larıyla:

| Komut | Gerçek sonuç |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/unit/planning tests/integration/test_candidate_query_planning.py -q` | 155 passed, 2.78 s |
| `.\.venv\Scripts\python.exe -m pytest -q` | 537 passed, 9.21 s |
| `.\.venv\Scripts\python.exe -m ruff check .` | All checks passed |
| `.\.venv\Scripts\python.exe -m pip check` | No broken requirements found |

Önceki 382 test korunmuştur. Yeni testler katalog hataları, çekirdek alternatifleri,
sıralama, tercih/onay ayrımı, filtre çelişkileri, sorgu bütçesi, dışa aktarım
kurcalaması, kişisel veri sızıntısı, yeniden çıkarım kontrolü ve EN/TR PDF/DOCX
entegrasyonunu kapsar. Tokenizer ile 19 yeni Python dosyasında 0 yorum token'ı sayıldı.

Hazır QueryPlanner, beş becerili sentetik aday ve tek backend rolü için beş ısınma
sonrası 100 ölçüm: medyan 4.073 ms, p95 5.271 ms. Ölçüm katalog ilk yüklemesini,
PDF/DOCX parse süresini veya sağlayıcı gecikmesini içermez; bu ortamın gözlemidir,
performans garantisi değildir.

## Sınırlar ve sonraki entegrasyon

Katalog teknoloji rolleriyle sınırlıdır; genel meslek sınıflandırması değildir.
Skorlar veri üzerinde kalibre edilmemiş kurallardır. Olumsuz/eksik CV ifadelerinin
yorumlanması Task 05'e aittir; planlayıcı zaten zenginleştirilmiş sonucu kullanır.
Sorguların canlı ilan kapsaması veya sağlayıcıya uygunluğu bu görevde ölçülmedi.
Konumlar kayıt sistemiyle çözülmez. Ayrı başlıkların anlam eşdeğerliği yalnızca
katalogda açıkça tanımlanır; semantik model kullanılmaz.
Onaylı bütün beceriler/katalog rolleri, sınırlı çıktı listelerinde görünmeyebilir.

Task 07 TF-IDF, bu planlayıcıdan bağımsız yerel metin özellikleri üretmelidir.
Task 08 ve sonraki embedding, karma sıralama, eşleşme açıklaması ve değerlendirme
bileşenleri rule_score'u eğitimli olasılık gibi kullanmamalıdır.
Tasks 07–14 entegrasyonunda UI açık rol/beceri onayı toplamalı; sağlayıcı
adaptörleri yalnızca doğrulanmış discovery payload'unu tüketmeli, sonuçları ortak
CanonicalJob'a çevirmeli ve plan kısıtlarını korumalıdır.
Önerilen iyileştirmeler rol kataloğu uzman incelemesi, kontrollü konum seçimi,
onay/tercih geçmişi ve gerçek sağlayıcı yetenek testleridir.
Task 07 bu değişiklikte başlatılmamıştır.
