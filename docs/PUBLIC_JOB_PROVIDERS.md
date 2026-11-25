# Lever ve Greenhouse ilan sağlayıcıları

Task 10, kamuya açık şirket panolarından gelen ilanları mevcut `CanonicalJob` sözleşmesine dönüştürür. Jooble REST erişimi sağlanamadığından bu görev şirket panolarından alım üzerine kuruldu. Mevcut TF-IDF, E5 ve hibrit puanlama doğrudan normalleştirilmiş kayıtları kullanabilir.

## Kullanım ve katalog

```powershell
.\.venv\Scripts\python.exe scripts/check_job_providers.py
.\.venv\Scripts\python.exe scripts/check_job_providers.py --provider lever --board trendyol
.\.venv\Scripts\python.exe scripts/check_job_providers.py --provider greenhouse --board medsien
```

Bu komutlar yalnızca kataloğu okur. Belgeli izinleri bulunan ve etkin bir panoda `--live --board <pano-kimliği>` sınırlı API kontrolünü başlatır. `--catalog` ile sürümlü yerel katalog seçilebilir. CLI gövde içeriği veya açıklama yazdırmadan pano kimliğini, özgün kariyer bağlantısını, izinleri, sonuç durumunu, HTTP kodunu, zaman ve kayıt istatistiklerini, kalite dağılımını ve bilinen metadata adetlerini verir. Sonuç eksik veya başarısızsa çıkış kodu 1 olur.

`configs/job_boards.json` dört şirket içerir. Kataloğun doğrulaması yereldir. Kimlikler ve sağlayıcı hedefleri benzersiz, slug ve token tek yol parçası, kariyer ve referans bağlantıları HTTPS olmalıdır. Lever için `global` veya `eu` seçilir. Greenhouse için kurulum bölgesi alanı boş kalır. Pano durumu, işveren kimliği, son inceleme tarihi ve alım/işleme izinleri ayrı alanlardadır. Pazar etiketi ilan konumu filtresine kaynak olmaz. İnceleme ayrıntıları ve canlı erişim durumu [API kullanım incelemesinde](PUBLIC_JOB_API_REVIEW.md) yer alır.

```python
from careermatch.providers import JobDiscoveryService, ProviderRegistry, load_board_catalog

service = JobDiscoveryService(ProviderRegistry(load_board_catalog()))
```

Bir async iş akışı `await service.fetch_boards(board_ids, live=True)` çağırabilir. Testler ve yerel sentetik akışlar `httpx.MockTransport` enjekte eder ve `live` bayrağını kullanmaz. Kayıt defteri her sağlayıcının özelliklerini ve adaptörünü tutar. `JobProvider` protokolü ve ortak `BoardProvider` sayfa işleme döngüsü yeni bir sağlayıcıya genişletilebilir.

## Ağ istekleri

Tek HTTP istemcisi bir keşif işlemi boyunca bağlantıları yeniden kullanır. Üç sabit API alan adına TLS doğrulamalı HTTPS GET gönderilir. İstek adresleri pano kimliği ve sağlayıcı parametrelerinden oluşturulur. Yönlendirmeler reddedilir, ortam proxy ayarları kullanılmaz ve ilan bağlantıları otomatik açılmaz. Uzak yanıt üstbilgilerinin taşıdığı oturum bilgisi sonraki GET isteğine eklenmez. İsteklerde yalnız teknik üstbilgiler bulunur.

| Sınır | Varsayılan |
|---|---:|
| Pano / işlem | 8 |
| Lever sayfası / pano | 5 |
| Lever sayfa boyutu | 50 |
| İşlenen ham kayıt / pano | 250 |
| İşlenen ham kayıt / işlem | 1.000 |
| HTTP denemesi / işlem, yeniden denemeler dahil | 24 |
| JSON gövdesi / yanıt | 4 MiB |
| Son açıklama / ilan | 20.000 karakter |
| Bağlanma / okuma | 4 sn / 8 sn |
| Getirme bütçesi | 30 sn |
| Aynı sunucuya istek başlangıçları arası | en az 0,25 sn |

Bekleme ve akış okuma, kalan işlem süresiyle sınırlandırılır. JSON okunurken gövde büyüklüğü denetlenir. İstemci sıkıştırmasız yanıt ister, sıkıştırılmış yanıtı reddeder. JSON medya türü ve beklenen üst yapı doğrulanır. Bağlantı ve geçici okuma sorunları, 429 ve 500/502/503/504 en çok iki ek deneme alır. 429 için `Retry-After` saniye veya tarih biçiminde okunur. Varsayılan beş saniyelik yeniden deneme eşiğini aşan beklemede istek bırakılır ve aynı işlemde sunucunun bekleme bilgisi korunur. 401/403/404 ve geçersiz JSON yeniden denenmez. Bunlar proje sınırlarıdır.

Lever kısa veya boş sayfada durur. Aynı ilan kimliği kümesini tekrar döndüren sayfa durdurulur. Sayfa, kayıt, deneme veya zaman sınırına ulaşıldığında önceki kayıtlar korunur ve pano eksik olarak işaretlenir. Greenhouse ilan listesini tek istekte alır. Kayıt veya bildirilen toplam sınırı aştığında işlenen kısım eksik sonuç sayılır. Bireysel hatalı kayıtlar sayılır. Bir panonun hatası diğer panoları silmez.

## Veri dönüşümü

| Alan | Lever | Greenhouse |
|---|---|---|
| İlan kimliği | Kurulum bölgesi, pano slug'ı ve metin `id` | Pano token'ı ve sayısal ilan `id` |
| Şirket ve başlık | Katalog şirketi ve `text` | Katalog şirketi ve `title` |
| Özgün bağlantı | `hostedUrl` | `absolute_url` |
| Açıklama | Birleşik düz metin veya HTML. Ayrı listeler ve ek metin sıralı eklenir. Birleşik alan eksikse giriş ve gövde parçaları kullanılır. | `content` içindeki HTML ve karakter varlıkları düz metne dönüşür. |
| Konum | `location` ve varsa `allLocations`. ISO biçimindeki açık ülke alanı aktarılır. | `location.name` ham konum olarak saklanır. |
| Çalışma ve istihdam | Tanınan `workplaceType` ve `categories.commitment` | Alanlar bilinmiyor. |
| Güncelleme / yayın | İkisi de bilinmiyor | Saat dilimli `updated_at` UTC'ye çevrilir. Yayın tarihi bilinmiyor. |

Özgün ilan URL'si HTTPS olmalı. Kullanıcı bilgisi veya gizli URL parametresi içeren bağlantı reddedilir. Mevcut sözleşmede ayrı başvuru adresi, ücret veya kapanış zamanı alanı bulunmadığından bu değerler aktarılmaz. Greenhouse'da `internal_job_id` paylaşan ayrı ilanlar farklı kimlikte kalır. İşveren tarafından tanımlanan metadata, departman ve ofisler ülke, rol, uzaktan çalışma veya beceri tahmini için kullanılmaz. Geçersiz güncelleme zamanları güvenli bir uyarı üretir. Yerel alım zamanı ayrı tutulur. Yayın tarihi filtresi alım veya güncelleme zamanını kullanmaz.

Temizleyici Unicode NFC, Türkçe karakterler, C++, C#, .NET ve Node.js gibi teknik ayrımlar, başlık ve madde sınırlarıyla düz metin üretir. Betik, stil ve gömülü öğelerin içeriği atılır. HTML kaynakları açılmaz. Aynı bölüm bir kez tutulur. Alan başına 200.000 karakter giriş sınırı uygulanır. Kesilen veya yalnızca parça içeren açıklamalar `snippet`, açıklamasız kayıtlar `missing` olur. Task 09 metin konumları son normalize açıklamayı baz alır.

## Keşif çıktısı ve filtreler

`DiscoveryResult` normalleştirilmiş ilanları, pano bazında sonuçları ve elenme sayılarını taşır. `BoardResult` mevcut `ProviderStatus` ile aynı durum ailesini kullanır. Ayrı `outcome` alanı boş pano, devre dışı pano, doğrulanmamış kimlik, eksik izin, erişim reddi, hız sınırı, zaman aşımı ve geçersiz yanıt gibi durumları ayırt eder. Başarılı önceki kayıtlar varsa terminal hata kısmi başarı olarak taşınır. HTTP denemeleri, geçerli sayfalar, alınan ve işlenen kayıtlar, normalleşen ve reddedilen kayıtlar ayrı sayılır. Enjekte edilen transporttan gelen ilanlar `demo` durumundadır.

İlk tekilleştirme sağlayıcı, pano ve dış ilan kimliğiyle yapılır. Diğer çakışmalar için mevcut SHA-256 URL kimliği kullanılır. İkinci aşamada URL, işveren, konum, çalışma biçimi ve istihdam türü birlikte eşleşmelidir. Daha tam açıklaması ve daha çok bilinen alanı olan kayıt tercih edilir. Alanlar farklı ilanlardan birleştirilmez. Sonuç sırası sabit ilan kimliğine göre belirlenir.

`SearchFilters` veya `JobSearchPlan` yerelde uygulanabilir. Ülke, şehir, çalışma biçimi, istihdam türü ve yayın yaşı kısıtları bilinen değerlerle değerlendirilir. Pano veya serbest metin konumundan ülke ve şehir çıkarılmaz. Ayrı ülke alanı olan TR, Türkiye ve Turkey aynı filtreyle karşılaşır. Bilinmeyen alanlar sonucu doğrulanamaz olarak işaretler ve kesin kısıttan geçiremez. Açıkça çelişen değerler ayrıca sayılır. Uzaktan etiketi, dünya çapında çalışma hakkı göstermez. Seçili sağlayıcılar istekten önce sınırlandırılır. Sonuç limiti ayrı sayılır. Anahtar kelime ve rol tercihleri yerel planda kalır. Bu sinyaller için katı sözcüksel ön eleme uygulanmaz.

Ağ katmanı aday profiline, CV dosyasına, vektöre veya özel tercihlere erişmez. Testler gerçek HTTP transportunu kapatır ve yalnız sentetik yanıtlar enjekte eder. PDF ve DOCX'ten elde edilen adaylar Task 05 ve 06 ile hazırlanıp mevcut TF-IDF eğitim kümesi ve sahte E5 arka ucuyla hibrit sıralamadan geçirildi. Gereksinim başlıkları, kaynak URL, açıklama kalitesi ve Task 09 kanıt durumları korundu.

## Ölçüm ve sonraki bağlantılar

Windows, Python 3.11.9 ve Intel64 Family 6 Model 154 işlemcide yarısı Lever, yarısı Greenhouse sentetik kayıtla ölçüldü. İki ısınma ve 10 ölçüm yapıldı. Ölçüm yalnız normalizasyon ile tekilleştirmeyi içerir.

| Kayıt | Kalan / tekrar | Normalizasyon medyan / p95 | Tekilleştirme medyan / p95 |
|---:|---:|---:|---:|
| 100 | 92 / 8 | 7,504 / 7,582 ms | 1,557 / 1,576 ms |
| 1.000 | 902 / 98 | 77,880 / 83,821 ms | 15,722 / 17,330 ms |

p95, on örnekte en yakın üst sıra yöntemiyle hesaplandı. Gerçek ağ gecikmesi ölçülmedi. Dört başlangıç panosunda kullanım onayı çözülmediğinden canlı API doğrulaması bekliyor. Task 11 izinli canlı kaynak olarak Jobicy’nin uzaktan iş akışını ekledi. Lever ve Greenhouse pano izinleri açık kaldı. [Jobicy kullanımı ve ölçümler](JOBICY_INTEGRATION.md) Task 12 kalıcılık ve önbellek için ayrı izinleri incelemeli. Task 13 mevcut aday planını keşif ve hibrit sıralamayla birleştirebilir.

Tam çevrimdışı koşuda önceki 935 test ve 102 yeni test geçti. Ruff ve bağımlılık denetimi başarılı. Olağan CI ve elle başlatılan embedding doğrulama iş akışları mevcut yapılarını kullanır. Uzak GitHub CI çalıştırılmadı.
