# Jobicy canlı ilan keşfi ve yerel hibrit eşleştirme

Task 11, Jobicy’yi belgelenmiş erişim ve yerel AI işleme iznine sahip ilk etkin canlı kaynak olarak ekler. Akış uzaktan çalışma ilanlarını kapsar. Lever ve Greenhouse’un mevcut dört panosu izinleri doğrulanana kadar kapalıdır. [API incelemesi](JOBICY_API_REVIEW.md)

## Tasarım ve kullanım

`ProviderRegistry` Jobicy’yi çok işverenli akış olarak kaydeder. `fetch_boards()` şirket panolarını, `fetch_jobicy()` ise `FeedQuery` değerlerini işler. Varsayılanlar `configs/jobicy.json` dosyasındadır. Erişim modu `public` ve anahtarsızdır. Ayar yüklemek ağ isteği başlatmaz. Çevrimdışı test transportu kaynak durumunu `demo`, izinli gerçek istek `live` olarak üretir.

```powershell
.\.venv\Scripts\python.exe scripts/check_jobicy.py
.\.venv\Scripts\python.exe scripts/check_jobicy.py --live --taxonomy both
.\.venv\Scripts\python.exe scripts/check_jobicy.py --live --geo turkiye --max-pages 1
.\.venv\Scripts\python.exe scripts/smoke_jobicy_matching.py --live --preset turkey-tech --check-count 20
```

Son komut canlı API kontrolünü ve yerel modeli tek çalıştırmada doğrular. Sadece erişim ve istatistik isteniyorsa `check_jobicy.py --live --preset turkey-tech` kullanılabilir. Taksonomi komutu yalnızca açıkça çağrıldığında sorgu gönderir. 25 Kasım 2026 tarihli dar doğrulanmış slug kümesi, her aday sorgusunda taksonomiyi yeniden çekme ihtiyacını kaldırır. Varsayılan preset `turkiye`, `anywhere`, `emea` için `engineering` çağırır. `data-science` ayrıca desteklenir. Rol, anahtar kelime veya aday bilgisi istek parametresi olarak gönderilmez.

## Ağ, sayfalama ve bütçe

Mevcut `httpx` istemcisi TLS doğrulaması, bağlantı yeniden kullanımı, yönlendirme reddi, sabit istek hedefi ve sınırlı JSON okuma sağlar. Jobicy için yalnızca `jobicy.com/api/jobs` ve `jobicy.com/api/jobs/status` üzerinden GET oluşturulur. API anahtarı, kullanıcı verisi ve `tag` gönderilmez. Sağlayıcının döndürdüğü logo ve dış bağlantılar açılmaz.

Varsayılan işlem en çok 6 sorgu, sorgu başına 2 sayfa ve 250 işlenen kayıt, sayfa başına 100 kayıt, toplam 1.000 kayıt ve 18 HTTP denemesi alır. Bağlantı 4 saniye, okuma 8 saniye, keşif bütçesi 60 saniye, yanıt sınırı 4 MiB'dir. Aynı süreçteki canlı çağrılar varsayılan 1,1 saniyelik aralığı paylaşır. Koordinasyon farklı örnek ve olay döngüleri için ortak zaman damgasını korur. Aynı IP'yi kullanan diğer süreçler ve makineler ayrı koordinasyon gerektirir.

Geçici bağlantı veya okuma hataları ve 429/500/502/503/504 için en çok iki ek deneme yapılır. 429 ve 503’ün `Retry-After` başlığı aynı isteği erteleyebilir. Bekleme bütçeye sığmıyorsa işlem kısmi sonuçla durur. Başarısız cursor yeni bir taramayı otomatik başlatmaz. Başarılı HTTP yanıtı uygulama durumu, kayıt sayısı, filtre yankısı ve cursor tutarlılığıyla birlikte doğrulanır. Cursor ayrıştırılmaz. Tekrarlanan cursor veya ilan kimliği kümesi durdurulur. Hatalı kayıtlar ayrı sayılır ve önceki geçerli sayfalar korunur.

## İlan ve coğrafya sözleşmesi

- `CanonicalJob` özgün HTTPS Jobicy ilan bağlantısını, işvereni, başlığı, değişmeyen Jobicy numarasını ve çevrim içi alım zamanını taşır. Sorgu ve cursor kimliğin parçası değildir. Saat dilimli `pubDate` UTC’ye çevrilir. Geçersiz veya makul aralığın dışında görülen tarihler bilinmiyor olarak işaretlenir. `lastUpdate` bireysel ilan güncelleme zamanı olarak kullanılmaz.
- Task 10 metin temizleyicisi `jobDescription` alanındaki başlık ve listeleri korur. `jobExcerpt` yalnızca asıl açıklama boşsa kullanılır. Boş açıklama `missing`, kısa özet veya kesilen metin `snippet` olur.
- `ListingMetadata` ham coğrafya etiketini, sektörleri, kıdemi, istihdam etiketlerini ve varsa ücret tutarı, para birimi ve dönemi taşır. Tek, tanınan istihdam türü kanonik alana geçer. Birden çok tür ve belirsizlik ayrıntıda kalır. Kıdemden yıl üretilmez. Geçersiz ücret aralığı, bilinmeyen para birimi veya dönem gerektiğinde boş bırakılır. Uygulama yalnızca tanıdığı para birimlerini etiketler ve para birimi dönüştürmez.
- Uzaktan ilan kapsamı varsayılan `remote` bilgisini sağlar. Açık hibrit veya ofis bilgisi bu alanı bilinmiyor yapabilir. Fiziksel çalışma ülkesi ile uzaktan başvuru coğrafyası ayrı kaldığından `CanonicalJob.country` sorgudan doldurulmaz.
- Açık Türkiye eşleşmesi, kısıtsız Anywhere ve tanınan EMEA ilişkisi bir coğrafya sinyali sağlar. Europe tek başına Türkiye için belirsizdir. Açık yabancı ülke listesi Türkiye’yi dışlayabilir. Tanınan özel metin kısıtları geniş etiketi geçersiz kılar. Açık ülke verisiyle çelişki veya ayrıştırılamayan kısıt belirsizlik doğurur. Coğrafya çıktısı hukuki çalışma iznini değerlendirmez.
- Kesin ülke, şehir, iş biçimi, yaş, sağlayıcı ve istihdam kısıtları yerelde uygulanır. Reddedilen, doğrulanamayan ve çıktı sınırında kalan kayıtlar ayrı sayılır. Rol ve kelime örtüşmesiyle erken eleme yapılmaz. `SearchFilters` veya doğrulanmış Task 06 planı kabul edilir.

`FeedDiscovery` sorgu bazındaki HTTP sonuçlarını, tekilleştirme ve filtre sayılarını, coğrafya kararlarını ve durumları taşır. Tekilleştirme daha tam geçerli kaydı korur ve hangi sorgularda görüldüğünü ekler. Maddi metadata uyuşmazlıkları uyarı alır. Coğrafya çakışmasında kesin olumlu karar verilmez. 100 kimliklik status grupları ortak bütçeyi kullanır. Dönmeyen kimliğin durumu `unknown` ve zaman damgası boş kalır. Hata nedeniyle sorgulanamayan kimlikler ayrıdır. `active_listings` yalnızca durum kontrolü olumlu sonuçlanan yerel filtre eşleşmelerini içerir. Akıştan kaybolan ilan kendiliğinden kapalı sayılmaz.

## Geçmiş ve yeni canlı doğrulama

25 Kasım 2026’daki proje sahibi PowerShell kontrolünde ilk sayfalarda Türkiye 45, Anywhere 31 ve EMEA 100 kayıt verdi. 176 satırdan 101 benzersiz kimlik kaldı. Bunlar tarihsel gözlemlerdir.

Aynı tarihte yaklaşık **21.05 Türkiye saati** itibarıyla yeni doğrulamada API **2.2.22** bildirdi. Üç sorgu tamamlandı.

| Sorgu | HTTP | Sayfa | Ham ve normalize |
|---|---:|---:|---:|
| `turkiye / engineering` | 200 | 1 | 45 |
| `anywhere / engineering` | 200 | 1 | 31 |
| `emea / engineering` | 200 | 2 | 127 |
| **Toplam** | | **4** | **203** |

**76 tekrar çıkarıldı ve 127 benzersiz kayıt kaldı.** Hatalı kayıt sayısı sıfır. 127 kaydın tam açıklaması, yayın tarihi ve tanınan istihdam türü, 30 kaydın en az bir ücret tutarı vardı. Çıktıda 31 saf Anywhere, 8 saf EMEA, 5 saf Europe ve 2 saf Türkiye etiketi görüldü. Diğer kayıtlar ülke veya karma etiket taşıdı. Türkiye filtresinde 45 uyumlu, 45 uyumsuz, 37 doğrulanamayan karar çıktı. 20 aktif, 0 kapalı, 0 bilinmeyen ve 107 kontrol edilmemiş benzersiz kayıt vardı. Durum sorgusu 21.05.42 TSİ'de yanıtlandı.

Sabit sentetik DOCX profili Python, FastAPI, SQL, PostgreSQL, Git ve Docker içeriyordu. İki yıllık deneyim ve Backend Developer rolü önceden belirlendi. Yayın zamanı ve ilan numarası azalan sırada 20 uygun ilan durum kontrolüne gönderildi. Aktif 20 ilan Task 07 eğitim derlemi ve onaylı CPU E5 `614241f622f53c4eeff9890bdc4f31cfecc418b3` ile sıralandı. Model yüklemesi ve çıkarım sırasında dış soket erişimi engellendi. Aktif olduğu doğrulanan ilanların yerel havuzu mevcut Task 09 ağırlıklarıyla işlendi.

İlk sırada göreli puan yaklaşık 0,967, kullanılabilir ağırlık 0,50 idi. Bu sonuç için gereksinim kanıtı değerlendirilemedi. İkinci sırada açık üç yıllık asgari gereksinimle iki yıllık sentetik profil karşılaştırıldı ve deneyim bileşeni 0,667 oldu. İlk beş sonuçta doğrulanmış zorunlu beceri eşleşmesi çıkmadı. Bu durum ilan metninde beceri bulunmadığını göstermez. Test, canlı bağlantı ve çıkarımı doğrular. Etiketli bağımsız kalite değerlendirmesi Task 15 kapsamındadır.

| Aşama | Süre |
|---|---:|
| İlan alımı, normalizasyon dahil | 5,828 sn |
| Normalizasyon | 0,375 sn |
| Tekilleştirme | 0,110 sn |
| Coğrafya ve yerel filtreleme | 0,125 sn |
| Durum isteği | 1,828 sn |
| Ölçülen ek aralık beklemesi | 0 sn |
| E5 yükleme | 22,548 sn |
| TF-IDF eğitimi / indeks | 0,018 / 0,052 sn |
| Semantik indeks | 6,867 sn |
| İlan gereksinimi yorumu / hibrit sıralama | 0,522 / 0,087 sn |
| **Uçtan uca** | **38,465 sn** |

İlan alımı dört ve durum kontrolü bir HTTP denemesi kullandı. İstek süreleri 1,1 saniyelik aralığı doldurduğundan ek uyku gerekmedi. Tek çalıştırmanın süreleri üretim gecikmesi tahmini olarak kullanılmamalı.

## Çevrimdışı doğrulama

`python -m pytest -q` 27,20 saniyede 1.103 testi geçti. 66 yeni test istek yapısını, cursor korumasını, hata durumlarını, ortak istek aralığını ve durum gruplarını kapsar. Sentetik İngilizce PDF ve Türkçe DOCX testleri Task 04–09 akışıyla çalışır. Kapalı, ülke açısından uyumsuz veya durumu doğrulanamayan kayıtlar aktif havuzdan çıkar. Kullanılan test transportu gerçek HTTP erişimini engeller. Ruff ve bağımlılık denetimleri başarılı. Uzak GitHub CI çalıştırılmadı.

## Commit öncesi güvenilirlik denetimi

25 Kasım 2026 saat 23.14 TSİ’de, önceki 21.05 çalıştırmasından ayrı tek bir sınırlı Jobicy geçişi yapıldı. Dört akış sayfası 204 kayıt verdi. 76 tekrar çıkarılınca 128 benzersiz ilan kaldı. Türkiye ve uzaktan çalışma kısıtları 45 ilanı kabul etti, 46 ilanı reddetti, 37 ilanı doğrulanamaz olarak ayırdı. Yayın zamanı ve eşitlik halinde sayısal ilan kimliği azalan sırada ilk 20 uygun ilan kontrol edildi. Yirmisi de aktif bildirildi ve mevcut E5 revizyonuyla sıralandı. İlk beşin sırası ve puanları önceki çalıştırmayla aynı çıktı. Önceki çalıştırmanın ham içerikleri saklanmadığından aşağıdaki metin ve yapı gözlemleri 23.14 çalıştırmasına aittir.

Sabit DOCX’teki Python, FastAPI, SQL, PostgreSQL, Git ve Docker metinde, kanonik beceri adlarında ve çıkarılan kanıt kayıtlarında bulundu. Python, FastAPI ve SQL açık kullanıcı kabulünü temsil eden `user_accepted` durumunda ve beceri başına 1,00 krediyle işlendi. PostgreSQL, Git ve Docker `detected_positive` durumunu ve beceri başına 0,75 krediyi korudu. Profil iki genel deneyim yılına ve `backend_developer` tercihine sahipti.

### Canlı sonuçların bileşenleri

| Sıra | Ham TF-IDF | Ham E5 | RRF | Beceri | Deneyim | Rol | Kullanılabilir ağırlık | Göreli puan |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0,200600 | 0,872683 | 0,966667 | — | — | — | 0,50 | 0,966667 |
| 2 | 0,218242 | 0,852352 | 0,907692 | — | 0,666667 | — | 0,60 | 0,867521 |
| 3 | 0,099060 | 0,853417 | 0,781579 | — | — | — | 0,50 | 0,781579 |
| 4 | 0,136511 | 0,851510 | 0,746429 | — | — | — | 0,50 | 0,746429 |
| 5 | 0,185493 | 0,844817 | 0,726697 | — | — | 0,50 | 0,55 | 0,706088 |

Yirmi ilanın bütün nihai puanları ve kullanılabilir ağırlıkları bileşenlerden bağımsız olarak yeniden hesaplandı. İlk sırada yalnız metin bileşeni vardı. `(0,50 × 0,9666667) / 0,50 = 0,9666667`. Kullanılabilir ağırlık, değerlendirilebilen bileşenlerin özgün katsayıları toplamıdır. İlk sıradaki kayıt `retrieval_only`, `not_assessable` ve `undetermined` durumlarını gösterir. İkinci sırada üç yıllık asgari deneyim, iki yıllık profil için 2/3 katkı üretti. Bu sonuç `insufficient_positive_evidence` durumundaydı. Üçüncü ve dördüncü sıranın dayanağı yalnızca metindi. Beşinci sırada `python_developer` katalog ilişkisi 0,50 rol katkısı sağladı. İlk dört unvan tam katalog adı veya eş adı olarak çözümlenmedi ve `ROLE_UNKNOWN` aldı. Katalog genişletilmedi.

İlk beş ilanda yorumlayıcı zorunlu veya tercih edilen beceri birimi üretmedi. Bu nedenle eşleşme ve eksik beceri listeleri boş, beceri bileşeni değerlendirilemez kaldı. İlk ilanda PostgreSQL ve Docker, ikincide PostgreSQL ve SQL, üçüncüde Python ve Kubernetes, dördüncüde Python ve REST API, beşincide Python, Docker ve SQL sınıflandırılmamış teknik geçişler arasındaydı. İlk sırada beceriye özgü deneyim belirsizliği, ikincide asgari deneyimin altında kalma, üçüncü ve dördüncüde deneyim belirsizliği bildirildi. İlk beşin tamamında kullanılabilir ağırlığın sınırlı olduğu belirtildi. Havuzda 19 ilanda teknik beceri adı bulundu. 18 ilanda zorunlu beceri kategorisi değerlendirilemedi. İki ilanda tanınan zorunlu beceriler profilde karşılanmadı, iki ilanda tercih edilen beceri açığı vardı ve 14 ilan yalnızca metinle sıralandı.

### Normalizasyon bulgusu ve düzeltme

İlk beş açıklama `full` kalitesindeydi. Ham HTML → normalize karakter sayıları sırasıyla 6.089 → 4.792, 3.995 → 3.252, 7.080 → 6.433, 6.698 → 6.057 ve 6.701 → 6.122 oldu. Beş ilandaki 27 HTML başlığının tamamının metni normalize açıklamada bulundu. İlk iki ilandaki 54 liste maddesinin işareti, iç paragraf yüzünden madde metninden ayrı satıra düşüyordu. Sonraki üç ilanda 123 liste işareti metinle aynı satırdaydı. Son üç ilanda yorumlayıcının başlık sözlüğüne girmeyen açık uçlu aday beklentisi başlıkları da görüldü. İlk beş ilanda kullanılan konum kuralına uyan ek bir metin kısıtı bulunmadı. Bu, kuralın tanıdığı ifadeler için bir gözlemdir.

Bağımsız sentetik örnek iki kusuru yeniden üretti. HTML temizleyici, `li` içindeki ilk paragrafın başında madde işaretini ayırıyordu. Gereksinim yorumlayıcısı, cümle bölme deseninin ayırdığı tek başına noktayı yeni bağlam saydığı için sonraki maddeleri bölüm dışına çıkarıyordu. Temizleyici madde işaretini ilk metne bağlayacak, yorumlayıcı boş noktalama parçalarını atlayacak şekilde düzeltildi. Bağımsız bir satır içi cümle bölümden ayrılmaya devam eder. Zorunlu ve tercih edilen bölümler sentetik PDF/DOCX hattında test edildi. Ortak ve geliştirme değerlendirme kümelerindeki 268 aday–ilan çifti için eski ve yeni gereksinim çıktıları birebir karşılaştırıldı ve eşleşti.

İlk beşteki boş beceri sonuçları, kullanılan tanıma kurallarıyla üretildi. Liste ve noktalama hatalarının bu beş ilanda tek başına beceri eşleşmesini engellediği gösterilemedi. Yeni canlı çağrı yapılmadan düzeltme sentetik testlerle doğrulandı. Gösterilen sıralama, yayına göre seçilip aktifliği doğrulanan 20 ilanın içindedir. Kalan uygun ilanların da değerlendirilmesi ve durum hatalarında havuzun nasıl doldurulacağı Task 13 kapsamındadır. Yeni başlık ve unvan kurallarının etkisi ile skor yorumunun bağımsız değerlendirmesi Task 15 kapsamındadır.

Tam çevrimdışı koşuda önceki 1.103 test ve iki yeni regresyon birlikte geçti. Sonuç 1.105 başarılı test ve 27,48 saniye oldu. Ruff, bağımlılık ve Git farkı denetimleri de geçti.

## Sonraki bağlantılar

Task 12 `FeedListing`, `StatusEntry` ve kaynak bağlantısıyla saklama, tazelik ve durum geçmişini tasarlayabilir. Saatlik senkronizasyon kuralına ve kapalı ilanların aktif havuzdan çıkmasına uyulmalı. Bu görev ham yanıtları, gerçek ilan açıklamalarını ve aday vektörlerini kalıcı depoya yazmaz. Mevcut kaynak, Jobicy’nin yayımladığı uzaktan çalışma ilanlarıyla sınırlıdır. Metin kısıtı ve coğrafya eşlemesi dar kurallara dayanır. İşveren veya ATS durumunun bağımsız kontrolü bu API’nin kapsamı dışındadır.

## Task 12 kalıcı Jobicy havuzu

`python scripts/sync_jobs.py --live --preset turkey-tech` ülke veya aday tercihiyle ön eleme yapmadan izinli normalleştirilmiş sonuçları saklar. Durum kimlikleri dosyadaki kontrol geçmişine göre seçilir. Task 11’in yukarıdaki ölçümleri kendi tarihlerindeki bellek içi çalıştırmalara aittir. Task 12 ölçümleri ayrı kaydedilir. [SQLite ve senkronizasyon](JOB_STORAGE.md) · [E5 önbelleği](EMBEDDING_CACHE.md)

## Task 13

Öneri servisinde canlı eşitleme açık seçim gerektirir. Sabit `turkey-tech` kapsamını ve depodaki bekleme süresini `SyncCoordinator` yönetir. 26 Kasım 2026 Task 13 denetiminde 136 açık gözlemden Türkiye ve uzaktan çalışma için 47 ilan sıralandı. [İlk 10 ilan ve gözlenen kanıt kapsamı](RECOMMENDATION_SERVICE.md)
