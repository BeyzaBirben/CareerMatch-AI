# Task 13 · Öneri servisi

`CandidateService` bir PDF veya DOCX dosyasını bellekte analiz eder. `RecommendationService` kullanıcının gözden geçirdiği tercihlerle izinli ilanları sıralar. Aday, tercihlerini aynı oturumda değiştirip belge yüklemeden tekrar öneri alabilir.

## İlan kıdemi filtresi ve kanıt

Güncel havuz, mevcut izin, ilan durumu ve coğrafya denetimlerinden sonra isteğe bağlı kıdem seçimini uygular. Bütçe seçimi kalan ilanlara uygulanır. Sonuç, kıdemde elenen, bilinmeyen ve çelişkili ilan sayılarını raporlar. Önerilerde rol kanıtı, kıdem kaynakları ve seçili filtreyle uyum ayrı alanlardır. Başlık ve sağlayıcı ile çalışma türü kaynakları farklı seviyeler bildirirse kıdem çelişkili olur. [Kıdem durumları ve filtre örnekleri](REAL_WORLD_ROLE_SENIORITY_VALIDATION.md)

## Streamlit entegrasyonu

Task 14 arayüzü analiz ve öneri çağrılarını ayrı kullanıcı eylemleriyle başlatır. Servisler kaynak moduna göre paylaşılır. Her oturum kendi profilini, tercihlerini, son isteğin sayaçlarını ve sonucunu tutar. Sonuçları tekrar göstermek yalnızca yerel güncellik kontrolü yapar. Aşağıdaki Task 13 ölçümleri servis doğrulamasına aittir. [Task 14 tarayıcı ölçümleri ve ekranlar](STREAMLIT_UI.md)

## Uygulama sözleşmesi

Uygulama başlatılırken servisleri bir kez oluşturun. İlk kurulumda `initialize_storage()` şemayı oluşturur veya doğrular. Bu adım ağ erişimi gerektirmez. SQLite erişimi, veri bütünlüğü ve şema sorunları öneri çağrısında `storage_unavailable` olarak döner.

```python
from careermatch.planning import SearchPreferences
from careermatch.schemas import SearchFilters
from careermatch.services import CandidateService, RecommendationOptions, RecommendationService

candidate_service = CandidateService()
recommendation_service = RecommendationService()
recommendation_service.initialize_storage()
```

Task 14 belge yüklendiğinde aşağıdaki çağrıyı yapabilir. `analysis.status == "ready"` olduğunda `analysis.extraction.mentions` içindeki kanıt durumları ve özgün metindeki konumlar ile `analysis.suggested_roles` inceleme ekranına verilir. `analysis.missing` deneyim ve rol seçimi gibi açıkta kalan alanları gösterir. `analysis.warnings` şifreli belge, desteklenmeyen biçim ve yetersiz metin gibi durumları ayırt etmeyi sağlar.

```python
analysis = candidate_service.analyze_resume(content, filename, language="tr")
```

Aşağıdaki değerler gösterimdeki sentetik kullanıcının açık seçimleridir. Arayüz bu değerleri kendi oturumundaki onay formundan alır. Farklı bir adayın profilini, tercihlerini veya sonuçlarını paylaşmaz.

```python
preferences = SearchPreferences(
    selected_roles=("Backend Developer",),
    accepted_detected_skills=("Python", "FastAPI", "SQL"),
    filters=SearchFilters(country="Türkiye", remote_only=True),
)
options = RecommendationOptions(language="tr", years_experience=2, top_k=10)
result = recommendation_service.recommend(analysis.profile, preferences, options)
```

Etkin olay döngüsünde `await recommendation_service.recommend_async(analysis.profile, preferences, options)` kullanılır. Arayüz çağrı boyunca yüklenme durumunu gösterir. Tamamlandığında `result.status`, `result.sync.outcome`, `result.warnings` ve `result.recommendations` üzerinden görünümü günceller. Kullanıcı canlı eşitlemeyi seçerse seçeneklere `mode="live_if_due"` eklenir. Oturum bitince belge, analiz, plan ve sonuç referansları bırakılır. Uygulama kapanırken `recommendation_service.close()` işçiyi kapatır ve modelleri serbest bırakır.

## Adaydan yerel plana

1. Task 04 dosyayı doğrular, boyut sınırlarını uygular ve metni normalleştirir. Task 05 aynı metinden kanonik becerileri, ifade konumlarını ve kanıt durumlarını tek geçişte üretir.
2. Rol önerileri incelemeye sunulur. Rol seçimi gerektiğinde servis eşitleme veya çıkarımdan önce `role_selection_required` döner. Kullanıcı `accepted_detected_skills`, `additional_confirmed_skills` ve `excluded_skills` üzerinden karar verir. Task 09 kabul/onay için 1,00, pozitif tespit için 0,75 kredi uygular. Olumsuz, öğrenilen, belirsiz ve hariç tutulan ifadeler kendi kanıt sınıflarında kalır.
3. `QueryPlanner.prepare` ve `build` tercihleri doğrular. Deneyim yalnızca profilde mevcutsa veya kullanıcı `years_experience` verirse değerlendirilir. `result.plan` güvenilir oturum koduna açıktır. Profil, ham metin, eşleşen özgün ifadeler ve yerel sorgular olağan serileştirmeden çıkarılır.

## Sağlayıcı, güncellik ve sıralama havuzu

Varsayılan `local` modu veritabanını o anki saatle okur. Açık izinli `live_if_due` modunda Task 12 koordinatörü mevcut kira, bekleme ve kaynak izinlerine bakar. Yalnızca yapılandırılmış Türkiye, Anywhere ve EMEA mühendislik akışları ile herkese açık ilan kimlikleri gönderilir. Aday analizi ve sorgu planı yerelde kalır. Süre, yeniden deneme, sayfalama ve en çok 3 × 100 durum denetimi mevcut sağlayıcı/depolama ayarlarından gelir.

`JobRepository.fresh_snapshot()` izinli kayıt sayısını ve geçerli aktif adayları aynı kısa okuma işleminde verir. Seçim son aktif gözlemin zamanını ve saklama süresini kullanır. Varsayılan aktif gözlem süresi altı saattir. Süresi geçmiş, kapalı, durumu belirsiz ve hiç denetlenmemiş ilanlar elenir. Tekil bozuk kayıtlar sayılır. Demo ve canlı veritabanlarında şema modu ve kayıt kökeni birlikte doğrulanır.

Task 11 ilan coğrafyasını, açıklamadaki kısıtları ve mevcut konum kanıtını değerlendirir. Uyumsuz ve doğrulanamayan coğrafyalar ayrı sayılır. Şehir, çalışma biçimi, istihdam türü, kaynak ve yayın yaşı aynı sağlayıcı filtrelerinden geçer. Coğrafi uyum değerlendirmesi çalışma izni hakkında bilgi vermez.

Varsayılan bütçe 500, varsayılan sonuç sayısı 10, istenebilen en yüksek sonuç sayısı 50'dir. `configs/recommendation.json` uygulama bütçesini belirler. Açıkça verilen `options.top_k` çıktı sayısını belirler. Bu alan boşsa gönderilen filtrelerin `max_results` değeri en fazla 50 olacak şekilde uygulanır. Filtre de gönderilmediyse servis varsayılanı kullanılır. Bütçeye kadar uygun kimliklerin tamamı sıralanır. Daha büyük havuzlarda servis bütün uygun kayıtları tarar ve açık ilan kimliğinin SHA-256 değerine göre en küçük değerleri sınırlı bir yığında tutar. Bu seçim yayın tarihinden, adayın dilinden ve sözcük örtüşmesinden bağımsızdır. Bütçe dışında ilgili bir ilan kalabilir. `eligible`, `selected`, `omitted`, `selected_fingerprint` ve `RANKING_POOL_TRUNCATED` sonucu bu kapsamla birlikte sunar. Sıra ve Top-K yalnızca seçilen havuz için hesaplanır.

Çıkarımdan sonra güncel saatle yeni bir anlık okuma yapılır. Seçilen bütün kimlikler, içerik ve vektör girdi özetleri tekrar karşılaştırılır. Maddi değişiklikte `pool_changed` ve boş sonuç döner. Arayüz yeni bir istek başlatabilir. Son doğrulama, sağlayıcının bildirdiği `checked_at` anından sonra ilanın açık kalacağını garanti etmez.

## Modeller, kaynak ömrü ve kanıtlar

Her uygulama süreci bir servis ve ona bağlı bir `ModelResources` kullanabilir. Tek işçi ve kilit model başlatmayı ve çıkarımı koordine eder. Hazırlanmamış/boş havuzda modeller yüklenmez. TF-IDF önce kimliği sabitlenmiş güvenli JSON artefaktından yüklenir. Artefakt bulunmazsa Task 07'nin onaylı eğitim korpusu üzerinde bir kez eğitilir. Uyumsuz artefakt veya eksik E5 dosyaları `model_unavailable` döndürür. Kurulum düzeltildikten sonra yeniden istek yapılabilir. `resources.reset()` bellek içi kaynakları açıkça boşaltır. Yeni bir süreç kendi modellerini yükler.

E5, `intfloat/multilingual-e5-small` revizyonu `614241f622f53c4eeff9890bdc4f31cfecc418b3` ile yalnızca yerel dosyalardan çalışır. Task 08 sorgu/pasaj hazırlığı ve 384 boyutlu normalleştirilmiş vektörler kullanılır. Task 12 `SQLiteJobCache` yalnızca izinli ilan vektörlerini ilan, girdi özeti ve model kimliğiyle ilişkilendirir. İsabet, kaçırma, geçersiz vektör, yeniden hesaplanan ilan ve gerçek backend paket çağrıları ayrı raporlanır. Her istek güncel ilanlarla sözcüksel ve semantik indekslerini yeniden kurar. Model nesneleri ve izinli ilan vektörleri yeniden kullanılır. Aday vektörü yalnızca çağrı boyunca yaşar.

Task 09 `HybridRanker` sözcüksel ve semantik sıraları birleştirir. Bileşen ağırlıkları sırasıyla getirim 0,50, beceri 0,35, deneyim 0,10 ve rol 0,05'tir. Uygulanmış sağlayıcı filtreleri yeniden yorumlanmadan onaylı rol ve beceri kanıtları sıralayıcıya verilir. İşlenmiş gereksinimler, seçenekli gereksinimler, eşleşen ve kanıt bulunamayan zorunlu/tercih edilen beceriler, sınıflandırılamayan ifadeler ve deneyim ölçütü ayrı döner. Her sonuç sağlayıcı bağlantısı, işveren, özgün başlık, ilan ve durum zamanları, coğrafi gerekçe, göreli puan, ham benzerlikler, kullanılabilir ağırlık, kanıt kapsamı, neden kodları ve seçilen dilde açıklama içerir. `retrieval_only` için `evidence_limitation` metin benzerliğinin yeterliliği kanıtlamadığını açıkça belirtir.

Eşitleme `partial`, `failed` veya `rate_limited` dönerse geçerli yerel havuzdan `partial_success` üretilebilir. `deferred` ve `already_running` denemeleri ayrı görünür. `empty_local_pool`, `no_fresh_active_jobs`, `no_geographically_eligible_jobs` ve `no_jobs_matching_filters` boşluğun hangi aşamada oluştuğunu gösterir. İstemci `storage_unavailable`, `model_unavailable`, `resource_limit`, `ranking_failed` veya `internal_error` durumunda Türkçe/İngilizce güvenli mesajı gösterebilir.

## Çalıştırma

```powershell
python scripts/check_recommendations.py --demo --verify-equivalence
python scripts/check_recommendations.py --demo --real-model --language tr --verify-equivalence
python scripts/check_recommendations.py --local --top-k 10 --verify-equivalence
python scripts/check_recommendations.py --live-if-due --preset turkey-tech --top-k 10 --verify-equivalence
```

Demo, ayrı geçici SQLite dosyasında enjekte edilmiş HTTP taşıyıcısını kullanır. Varsayılan demo kodlayıcısı sentetiktir. Gerçek model gösterimi yerel ağırlıkları gerektirir. Eşdeğerlik denetimi aynı süreçte önce normal isteği yineler, sonra aynı modelle seçilen ilanların vektörlerini tekrar hesaplar. Üçüncü geçiş yeniden hesaplanan vektörleri yazmaz. Karşılaştırma sıra, kimlik, açıklama ve kanıt için tam eşitlik, kayan nokta alanları için mutlak `1e-5` tolerans kullanır. Farklı boyutlardaki float32 model paketleri son basamaklarda farklılaşabilir.

## 26 Kasım 2026 doğrulaması

İngilizce sentetik PDF ve geçici demo veritabanında 6 ilan kaydedildi. 5 aktif ilan içinden 3 uyumlu, 1 uyumsuz ve 1 belirsiz ilan bulundu. Üç uygun ilan da sıralandı. Sentetik kodlayıcı ilk istekte üç vektörü bir pakette hesapladı, ikinci istekte üçü de önbellekten geldi. Türkçe DOCX ve İngilizce demo ilanlarıyla gerçek E5 aynı üç ilanı sıraladı. İlk istek belge analizi dahil 45,471 sn, yerel tekrar 0,104 sn sürdü. Backend Developer ilanında Python, FastAPI ve SQL için zorunlu gereksinim kanıtı bulundu. Her iki demoda yeniden hesaplama karşılaştırması geçti.

Canlı çalıştırmada 4 akış sayfası ve 2 durum paketi için 6 HTTP denemesi yapıldı. Akıştaki 201 gözlemin 77'si yinelenendi. 8 yeni ilan ve 116 değişmeyen ilan kaydedildi. Depodaki 136 ilanın 136'sı için aktif gözlem alındı. Türkiye ve uzaktan çalışma tercihleriyle 47 uygun, 49 coğrafi uyumsuz ve 40 doğrulanamayan ilan bulundu. Bütçe kesintisi sıfırdı. İlk 10 ilan aşağıdadır. Gösterilen sonuçların sağlayıcı kontrol zamanı 14.12.56 TSİ idi.

| Sıra | İlan | İşveren | Göreli puan | Kullanılan ağırlık | Gereksinim kanıtı |
|---:|---|---|---:|---:|---|
| 1 | [Software Engineer - Storage](https://jobicy.com/jobs/156940-software-engineer-storage) | Supabase | 0.966667 | 0.50 | `not_assessable` |
| 2 | [Senior Software Engineer, Product/AI](https://jobicy.com/jobs/156560-senior-software-engineer-product-ai) | Customer.io | 0.759524 | 0.50 | `not_assessable` |
| 3 | [Data API Engineer](https://jobicy.com/jobs/156939-data-api-engineer) | Supabase | 0.733918 | 0.60 | `insufficient_positive_evidence` |
| 4 | [Full-Stack Engineer (Backend Leaning) - Creative Agents](https://jobicy.com/jobs/155939-full-stack-engineer-backend-leaning-creative-agents) | Elevenlabs | 0.640000 | 0.50 | `not_assessable` |
| 5 | [Senior Software Engineer, Backend](https://jobicy.com/jobs/156558-senior-software-engineer-backend-4) | Customer.io | 0.612454 | 0.50 | `not_assessable` |
| 6 | [Python Engineer](https://jobicy.com/jobs/149543-python-engineer) | Canonical | 0.603147 | 0.55 | `not_assessable` |
| 7 | [Python and Kubernetes Software Engineer - Data, Workflows, AI/ML & Analytics](https://jobicy.com/jobs/149563-python-and-kubernetes-software-engineer-data-workflows-ai-ml-analytics) | Canonical | 0.579540 | 0.50 | `not_assessable` |
| 8 | [Microservices Engineer](https://jobicy.com/jobs/149558-microservices-engineer) | Canonical | 0.574444 | 0.50 | `not_assessable` |
| 9 | [Software Engineer - Secure Container Images](https://jobicy.com/jobs/150994-software-engineer-secure-container-images) | Canonical | 0.569206 | 0.50 | `not_assessable` |
| 10 | [Senior Web Engineer - Subscriptions](https://jobicy.com/jobs/156186-senior-web-engineer-subscriptions) | Spotify | 0.539000 | 0.50 | `not_assessable` |

Supabase Storage ilanında 0,966667 puana yalnızca metin benzerliği katkıda bulundu. Data API Engineer ilanında üç yıllık asgari deneyim değerlendirildi. Adayın açıkça bildirdiği iki yıl bu eşiğin altındaydı. Boş beceri açığı listesi bu ilanlardaki bütün gereksinimlerin karşılandığını göstermez. Bu canlı havuzda bağımsız uygunluk etiketleri bulunmuyor.

| Gerçek E5 ölçümü | İlk istek | Aynı süreçte yerel tekrar | Yerel tam yeniden hesaplama |
|---|---:|---:|---:|
| Ağ denemesi | 6 | 0 | 0 |
| TF-IDF yükleme / fit | 1 / 0 | 0 / 0 | 0 / 0 |
| E5 yükleme / aday çıkarımı | 1 / 1 | 0 / 1 | 0 / 1 |
| İndeks kurma / yeniden kullanma | 1 / 0 | 1 / 0 | 1 / 0 |
| İlan vektörü isabet / kaçırma | 20 / 27 | 47 / 0 | 0 / 47 |
| İlan kodlayıcı paket çağrısı | 8 | 0 | 13 |
| Eşitleme (sn) | 8,873 | 0 | 0 |
| TF-IDF / E5 başlatma (sn) | 0,037 / 51,817 | 0 / 0 | 0 / 0 |
| SQLite okuma / filtreleme (sn) | 0,138 / 0,146 | 0,167 / 0,148 | 0,249 / 0,230 |
| Vektör arama / ilan çıkarımı (sn) | 0,264 / 17,306 | 0,321 / 0 | 0,252 / 29,117 |
| Sözcüksel / semantik indeks (sn) | 0,360 / 17,696 | 0,413 / 0,491 | 0,294 / 29,495 |
| Aday çıkarımı / açıklama (sn) | 0,055 / 0,009 | 0,032 / 0,009 | 0,043 / 0,009 |
| Son uygunluk denetimi (sn) | 0,229 | 0,282 | 0,250 |
| Öneri isteği (sn) | 82,183 | 4,535 | 33,566 |

İlk uçtan uca süre 82,235 sn idi. Belge ayrıştırma 0,0041 sn, beceri çıkarımı 0,0011 sn ve yerel planlama 0,0047 sn sürdü. Tablodaki alt sürelerin bazıları kapsayıcı sürelerin içindedir. Canlı ilk istek sağlayıcı erişimi ve ilk model yüklemesini içerir. Yerel tekrar ve doğrudan yeniden hesaplama aynı süreçte, yeni ağ isteği olmadan yapıldı. İlk 10 sonuç belirlenen tolerans içinde eşdeğerdi. Ölçümler bu makineye, havuza, model durumuna ve saate aittir.

Son sürümle ayrı bir `--local --top-k 10 --verify-equivalence` sürecinde üç isteğin de ağ denemesi sıfırdı. Aynı 47 ilanın seçili havuz özeti `fc8edac6588d1857b914f58462859d0218651a40739ecdb74de1a0eaef1ef95d` olarak doğrulandı. Yeni süreçte ilk çağrı 19,017 sn, ikinci çağrı 4,115 sn, bütün ilanların yeniden hesaplandığı üçüncü çağrı 33,761 sn sürdü. İlk iki istekte de 47 kalıcı vektör bulundu. Üçüncü istekte 47 vektör 13 pakette hesaplandı ve sonuç karşılaştırması geçti. İlk ve ikinci isteğin hibrit sıralama süreleri 0,290 ve 0,187 sn idi. Türkçe demo çalıştırmasında eşitlemenin zamanının gelip gelmediğini denetlemek 0,0022 sn sürdü. Canlı çalıştırmada koordinatörün ağ ve kayıt işlemlerini kapsayan süre 8,812 sn idi.

Ayrıca `--local --top-k 50 --verify-equivalence` ile karşılaştırma 47 uygun ilanın tamamına genişletildi. Önbellekli ve yeniden hesaplanan sonuçlar aynı toleransla eşleşti. SQLite bütünlük kontrolü geçti. 47 vektörün tamamı kayıtlı ilanlara bağlıydı ve yabancı anahtar hatası sıfırdı.

Python 3.11.9 ile `python -m pytest -q` önceki 1.155 ve yeni 39 testin tamamını 86,76 saniyede geçirdi. Dış DNS ve soket erişimini engelleyen bağımsız tam koşuda 1.194 test 76,08 saniyede geçti ve sıfır dış bağlantı girişimi gözlendi. `python -m ruff check .`, `python -m pip check` ve `git diff --check` başarılıydı. Python token denetiminde eklenen yorum sayısı sıfırdı. Senaryolar iki dilde belge analizi, aday gizliliği, eşzamanlı istekler, kısmi sağlayıcı hatası, bekleme ve kira, tazelik, coğrafya, model yükleme hatasından dönüş, kaynak kimliği ve son anda değişen ilanları kapsar.

## Task 15 model selection

Pass a named profile through `ModelResources`. Both experimental names select .40/.40/.15/.05 by default. Results record the profile, the source of its weights and the configured vector. On a lexical artifact miss, initialization verifies and fits the approved training file in memory. See the [profile and lexical identity contract](FINAL_BACKEND_AI_VALIDATION.md).

## İlan deneyimi ve alternatif gruplar

Öneri nesnesi gereksinim gruplarını ve yorumlanan deneyim kanıtını taşır. Eşleşme ayrıntıları, beceri açığı ve tanılama arşivi aynı öneri kanıtından beslenir. Alternatif grupta bir becerinin desteklenmesi grubun karşılanması için yeterlidir. Genelden ayrı teknoloji süresi, adayın toplam deneyimiyle karşılaştırılmaz. [Örnekler ve sınırlar](REAL_WORLD_REQUIREMENT_EXTRACTION_VALIDATION.md)

## İsteğe bağlı sıralama politikası seçimi

`RecommendationOptions.ordering_policy` varsayılan olarak `legacy` değerini taşır ve isteğe bağlı olarak `evidence_aware`, `coverage_adjusted` veya `evidence_grouped` politikalarını seçebilir. Sıralama politikası aday beceri çıkarımını, profil profilini ve mevcut `relative_score` hesabını değiştirmez; yalnızca sıralama puanını, sırayı ve `QualificationEvidence` açıklamasını üretir. [Politika karşılaştırması ve duman testi](REAL_WORLD_EVIDENCE_AWARE_RANKING_VALIDATION.md)

## Sınırlı ilan yorumlama önbelleği (Görev 17-H)

`ModelResources`, süreç içi sınırlı LRU `JobInterpretationCache` (`1024` kayıt / `8 MiB` boyut sınırı) ile ilan başlık, açıklama ve yapılandırılmış gereksinim özetinden türetilen değişmez `JobRequirements`, `RoleEvidence` ve `SeniorityEvidence` çıktılarını güvenli biçimde paylaşır. İzin iptali (`permission_revoked`), kaynak sıfırlama (`reset()`) veya girdi değişikliği ilgili girdileri geçersiz kılar; aday verisi ve puanlar önbelleğe alınmaz. [İlan yorumlama önbelleği doğrulaması](REAL_WORLD_JOB_INTERPRETATION_CACHE_VALIDATION.md)
