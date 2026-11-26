# İlan deposu ve güncellik

Task 12, izinli Jobicy ilanlarını yerel bir SQLite dosyasında tutar. İlanların keşfi, sağlayıcının kullanılabilirlik bildirimi ve adayın coğrafi uygunluğu ayrı gözlemlerdir. Bir ilanın aktif havuza girebilmesi için Jobicy tarafından yakın zamanda açıkça aktif bildirilmesi gerekir.

## Şema ve bağlantılar

| Tablo | Saklanan bilgi ve ilişki |
|---|---|
| `schema_migrations` | Uygulanan sıralı sürümler, UTC uygulama zamanı ve dosyanın `live` veya `demo` modu |
| `jobs` | Birincil anahtar `CanonicalJob.identity`. Doğrulanmış ilan, Jobicy metadata ve uyarılar tek JSON yükünde. Yayın ve gözlem zamanları, iki SHA-256 özeti, son yetkili durum ve son deneme ayrı sütunlarda |
| `provenance` | İlan, kamusal coğrafya, sektör ve sayfa boyutu başına ilk ve son gerçek gözlem |
| `status_history` | İlan, sağlayıcı kontrol zamanı, yerel gözlem zamanı, bildirilen durum ve deneme sonucu |
| `sync_runs` | Bir geçişin sahibi, kamusal kapsamı, başlangıç/bitiş zamanı, sonucu, sayımları ve güvenli hata kodları |
| `sync_state` | Sağlayıcı başına son girişim, son tam başarı, sonraki izinli zaman ve süreli kilit |
| `embeddings` | İlan, girdi özeti ve model parmak izi başına doğrulanan vektör |
| `revoked` | Kalıcı olarak erişimi kaldırılmış kaynaklar |

`provenance`, `status_history` ve `embeddings` kayıtlarının ilanla yabancı anahtar ilişkisi vardır. İlan silinince SQLite bağlı kayıtları aynı işlemde kaldırır. Kaynaktan alınan ham JSON gövdesi için bir tablo yoktur.

`Database.initialize()` dizini ve ilk şemayı açık çağrıda oluşturur. Ayar yüklemek dosya oluşturmaz. Sürümün kaynağı `schema_migrations` tablosudur. Göçler sırayla ve tek yazma işlemi içinde uygulanır. Hata işlemi geri alır. Bilinmeyen şema, farklı dosya modu, bozulma veya kilit zaman aşımı durumunda uygulama hata döndürür. Yeniden başlatma mevcut dosyanın üzerine boş bir veritabanı kurmaz.

Her işlem yerel dosyada kendi bağlantısını açar ve kapatır. Her bağlantıda yabancı anahtarlar aktiftir. Başlatma gerçek günlük modunun WAL olduğunu denetler. Yazıcı `BEGIN IMMEDIATE` ile kilidi alır. Varsayılan bağlantı ve kilit bekleme sınırları beşer saniyedir. Ağ çağrısı ve E5 hesaplaması boyunca SQLite yazma işlemi açık kalmaz. Dağıtımda dosyayı yerel diskte tutun. [Python 3.11 sqlite3](https://docs.python.org/3.11/library/sqlite3.html) · [SQLite WAL](https://www.sqlite.org/wal.html) · [SQLite yabancı anahtarları](https://www.sqlite.org/foreignkeys.html)

## Depo arayüzü ve kimlik

`JobRepository.upsert(listings)` bir grup doğrulanmış `FeedListing` alır. Sonuç sayacı eklenen, güncellenen, değişmeyen, eski gözlem, reddedilen, izin verilmeyen ve çelişkili kayıtları ayırır. `get_job(identity)`, `list_jobs(limit)` ve `list_jobs(limit, fresh_active=True)` bir `StoredJob` döndürür veya bunları listeler. `StoredJob.listing.job` doğrudan eşleştirmede kullanılabilir. Kaynak, sağlayıcı dış kimliği, özgün HTTPS bağlantısı, açıklama kalitesi, yayın tarihi ve özgün `fetched_at` korunur. `from_cache` yerel okuma bilgisidir. `observe`, `history`, `delete_job` ve `revoke_and_purge` sırasıyla sağlayıcı durumunu, geçmişini ve silme işlemlerini yönetir.

`jobicy:<id>` aynı ilanda coğrafya, sektör, sayfa ve süreçten bağımsızdır. Aynı kaydın tekrarı ikinci ilan oluşturmaz. İçerik özeti sıralı JSON anahtarları üzerinden alınır. İlan alanları, özgün URL, metadata ve uyarılar dahildir. Alınma zamanı ve sorgu kapsamı değişikliği içerik değişikliği sayılmaz. Model girdisinin ayrı özeti sayesinde maaş güncellemesi mevcut vektörü koruyabilir. Bir geçişte aynı kimliğin birden fazla sürümü görülürse depolama en yeni gerçek gözlemi inceler. Aynı zamandaki çelişkili sürümleri reddeder. Önceden saklanan ilana göre daha eski içerik onun yerini almaz. Her sorgunun gözlem zamanı korunur.

Kimlik araması için gerçek `EXPLAIN QUERY PLAN` çıktısı birincil anahtar indeksini, ilişkili sorgular için `provenance` bileşik indeksini kullandı. Kesin aktif havuz sorgusu `jobs_checked(status,checked)` ile zaman aralığını taradı ve sonuç sırası için geçici B-tree kullandı. Sıra yayın zamanı azalan, eşitlikte kimlik artandır. Diğer indeksler yayın sırası, son görülme, sıradaki durum denemesi, durum geçmişi yaşı, senkronizasyon başlangıcı ve vektörün son erişimi için tanımlıdır.

## İzin ve gizlilik

Jobicy için alım, yerel işleme, normalleştirilmiş ilanı saklama, türetilmiş ilan vektörünü saklama ve gösterim ayrı izinlerdir. Kamuya sunulan her ilanda Jobicy atfı ve özgün Jobicy URL’si korunur. Lever, Greenhouse ve yeni tanımsız sağlayıcıların canlı içeriği yazma kapısından geçmez. `revoke_and_purge("jobicy")` erişimi aynı dosyayı kullanan sonraki süreçlerde de kapatır ve içeriği bağlı vektörlerle birlikte kaldırır. Geri alınan iznin ardından yeni senkronizasyon başlayamaz. Demo gözlemleri yalnızca ayrı demo veritabanında kabul edilir. [Jobicy adil kullanım koşulları](https://jobicy.com/jobs-rss-feed#fair-use)

Kayıtlar yerel eşleştirme için kullanılır. Genel model eğitimi ve yeniden dağıtımı için izin varsayılmaz. Aday, CV dosyası, aday vektörü, tercihler, kişisel arama terimleri ve adayın sıralaması için kalıcı arayüz yoktur. Genel sorgu kapsamı doğrulanmış coğrafya ve sektör ile sınırlıdır. SQLite dosyası varsayılan olarak şifresizdir. Yerel klasör, yedekler ve işletim sistemi erişimleri dağıtım sahibinin denetimindedir. Satır silme, dosya sayfaları, WAL ve dış yedekler için fiziksel güvenli silme garantisi vermez.

## Senkronizasyon ve durum

`SyncCoordinator.due()` dosyadaki sağlayıcı durumunu okur. `run()` herhangi bir ağ çağrısından önce atomik olarak sahiplik alır. Sağlayıcı başına başlangıçlar arasında en az bir saat vardır. Tam veya başarılı boş geçişte yeni hedef, işlemin **bitişinden dört saat** sonrasıdır. Kısmi veya başarısız geçişte başlangıçta kaydedilen asgari süre geçerlidir. Kaydedilmiş `next_allowed` zamanı dosya yeniden açıldığında aynen uygulanır. Değişen ayarlar ilk uygun yeni geçişte etkili olur. Uzun `Retry-After` geri çekilmesi de sonraki izinli zamanı geciktirebilir. Kilit beş dakika geçerlidir. Süresi dolan sahibin yazma ve bitirme işlemleri yeni sahibin durumunu değiştiremez. Aynı dosyayla çalışan süreçler aynı sınırı paylaşır. Ayrı makineler, dosyalar veya doğrudan sağlayıcı araçları için aynı IP’nin kotasını dağıtım düzeyinde koordine etmek gerekir.

Akış sayfaları ve durum paketleri aynı HTTP deneme bütçesini, son işlem saatini ve istek aralığını paylaşır. Her paket en fazla 100 kimlik taşır. `max_status_batches` varsayılan olarak 3, izin verilen aralık 1–5’tir. Varsayılan geçiş en çok 300 ilan seçer. `check_count` geçiş için daha düşük bir toplam kimlik sınırı verebilir. Tekrar denemeleri de bütçeyi tüketir. Bir paket başarısız olursa önceki başarılı gözlemler uygulanır. Yalnızca gerçekten gönderilmiş başarısız paketin kimliklerine deneme kaydedilir. Henüz gönderilmeyen kimliklerin durumları ve deneme zamanları korunur. [Jobicy API tanımı](https://jobicy.com/api/openapi.json)

Aktif bir onayın süresi, şimdiki zaman + hedef aralık + **beş dakikalık pay** içinde dolacaksa yenileme sırasına girer. Varsayılanlarda eşik onaydan 1 saat 55 dakika sonradır. Böylece dördüncü saatteki geçiş eski onayı altıncı saatten önce yenileyebilir. Hiç denenmemiş kayıtlar, süresi dolan onaylar, yaklaşan aktif onaylar ve kalan uygun denemeler bu sırayla seçilir. Kapalı ve bilinmeyen durumlarda erken yenileme yapılmaz. Yığılmada aç kalmayı önlemek için hedef aralık ile TTL’nin büyük olanının iki katı kadar bekleyen uygun kayıtlar önce işlenir. Her sınıfta son deneme veya ilk görülme zamanı, eşitlikte hiç denenmemiş olma, ilk görülme ve kimlik sırayı belirler.

Geçiş raporunda `selected` seçilen kimlik, `processed` geçerli zamanlı sağlayıcı sonucu, `remaining` seçilip doğrulanamayan kimlik sayısıdır. `failed` sonuç alınamayan gerçek denemeleri, `unattempted` hiç gönderilmeyenleri gösterir. `completed_batches` ve `http_attempts` başarılı paket ve gerçek durum HTTP denemesi sayılarını verir. Seçim sınırının dışındaki havuz bu sayaçlara dahil edilmez. Kapasiteyi sürekli aşan yük, uzun sağlayıcı beklemeleri ve geç çağrılan senkronizasyon güncellik boşlukları oluşturabilir. Task 13 `due()` ve `run()` üzerinden geçişi tetikleyecektir.

Sonuçlar tam, boş, kısmi, ertelenmiş, çalışıyor, hız sınırlı, izinsiz ve başarısız durumlarını ayırır. Başarılı sayfalardaki ilanlar korunur. Akışta bulunmamak, başka bir sorgu kapsamı, eksik sayfa veya ağ hatası kapanış kanıtı değildir. Geçiş başlangıcı, kamusal sorgular ve yazılan kayıt sayıları kalıcıdır. Ağ beklerken süreç sonlanırsa aşılmış kilit ve önceki geçişin durumu sonraki izinli geçişte toparlanır.

Yerel saklama süresini dolduran ilanlar, bakım sırasını beklerken bile kesin aktif havuzdan ve yeni durum kontrolünden çıkarılır. Altı saatlik varsayılan güncellik sınırı Jobicy’nin yetkili `checkedAt` zamanından hesaplanır. Tam sınırda ilan eskimiştir. İleri tarih veya başarısız deneme aktiflik yaratmaz. Son başarısız deneme ayrıca görünür. Önceden onaylanmış aktif kayıt, kalan güncellik süresince kullanılabilir. Kontrol edilmemiş, bilinmeyen, kapalı ve eskimiş ilanlar kesin aktif havuzun dışındadır. Yeniden açılma için daha yeni bir aktif bildirimi gerekir. Aynı zamanlı çelişkide kapalı, ardından bilinmeyen önceliklidir. Durum kontrolü ve veritabanı okuması son akış gözlemini ilerletmez. Bu havuz işverenin başvuru sistemini bağımsız olarak doğrulamaz.

## Yapılandırma, bakım ve komutlar

Varsayılan yerel yol `data/local/careermatch.sqlite3`. Yönetici ayarları `configs/storage.json` içinde bulunur. Saklama süresi son gerçek akış gözleminden itibaren 30 gün, durum ve senkronizasyon geçmişi 30 gün, üst sınırlar 10.000 ilan ve 10.000 vektördür. Bunlar uygulama tercihleridir. Kapasite aşımında önce kesin aktif havuzun dışındaki eski kayıtlar çıkarılır. Vektör sınırında en eski erişim kullanılır. Tam, boş veya kısmi geçişin sonunda sınırlı bir bakım grubu çalışır. Başarısız bir geçiş eski kayıtlar üzerinde bakım başlatmaz. Bakım ayrıca komut satırından çalıştırılabilir. Deneme modunda aynı silme işlemleri işlem sonunda geri alınır. Yerel bakım, kapanış durumu üretmez.

```powershell
python scripts/check_storage.py --init
python scripts/check_storage.py --integrity-check
python scripts/sync_jobs.py --dry-run
python scripts/sync_jobs.py --live --preset turkey-tech
python scripts/check_storage.py --stats
python scripts/check_storage.py --freshness
python scripts/check_storage.py --cleanup --dry-run
python scripts/check_embedding_cache.py
python scripts/check_embedding_cache.py --real-model
python scripts/benchmark_storage.py
```

Gerçek temizliği çalıştırmak için bakım komutundaki `--dry-run` bayrağını kaldırın. İşletim sistemi zamanlayıcısı kurulmaz. Büyük bir birikimde bakım komutu birden fazla kez gerekebilir.

## Sentetik ölçümler

Windows, Python 3.11.9, Intel64 Family 6 Model 154. Her ölçekte geçici bir dosya, sentetik ilanlar, sabit uygulama saati ve ölçüm için monoton sayaç kullanıldı. Süreler tek yerel çalıştırmaya aittir, birimleri milisaniyedir.

| İşlem | 100 ilan | 1.000 ilan |
|---|---:|---:|
| Toplu ekleme | 26,43 | 175,54 |
| Aynı grubu tekrar yazma | 26,15 | 168,91 |
| Bir tekrarlı çift | 13,96 | 11,09 |
| Kimlikle okuma | 3,24 | 3,81 |
| Toplu durum yazma | 14,58 | 41,16 |
| Kesin aktif grubu okuma | 9,94 | 95,51 |
| Tüm vektörleri önbellekten alma | 18,66 | 107,52 |
| Bir içerik değişikliği ve geçersizleştirme | 11,73 | 13,70 |
| Yeniden açma ve bir ilan okuma | 2,78 | 3,02 |
| Süresi dolan kayıtları temizleme | 12,15 | 32,60 |
| Temizlikten önce dosya, bayt | 487.424 | 4.014.080 |

## Task 13 bağlantısı

Öneri hizmeti izinli senkronizasyonun zamanını sorgulayabilir, kesin aktif havuzu okuyabilir ve `FeedListing` üzerindeki coğrafya ve çalışma koşullarını yerelde değerlendirebilir. Uygun ilanların kanonik kayıtları, onaylı TF-IDF korpusu ve SQLite önbellekli tek E5 kodlayıcıyla mevcut `HybridRanker` arayüzüne verilir. Aday çıkarımı ve aday tercihleri bellekte kalır. Yerel saklama, aday çıkarımı, modelin uygulama ömrü veya etiketli öneri kalitesi değerlendirmesini üstlenmez. [Vektörlerin hazırlanması](EMBEDDING_CACHE.md)

## Task 12 canlı kalıcılık doğrulaması

26 Kasım 2026 saat 00.15 TSİ’de `turkiye`, `anywhere` ve `emea` için `engineering` kapsamında tek bir Jobicy geçişi tamamlandı. Dört akış sayfası ve bir toplu durum isteği toplam beş HTTP denemesi kullandı. Alınan 204 kaydın tamamı normalleştirildi. 76 tekrar çıkarıldı, 128 yeni ilan yazıldı. Güncellenen, reddedilen ve çelişkili kayıt sayısı sıfırdı. Uçtan uca senkronizasyon 4,905 saniye sürdü.

| Durum | Geçiş sonunda | Aynı dosya sabah yeniden açıldığında |
|---|---:|---:|
| Kesin aktif | 100 | 0 |
| Önceki aktiflik doğrulaması eskimiş | 0 | 100 |
| Kontrol edilmemiş | 28 | 28 |
| Kapalı / sağlayıcının bilinmeyen bildirdiği | 0 / 0 | 0 / 0 |

Yeniden açılan dosyadan 128 kanonik ilan, özgün Jobicy bağlantıları, canlı kaynak bilgileri ve kamusal sorgu kapsamlarıyla okundu. Kaydedilen bitiş zamanında 100 aktif ilanın 45’i uzaktan çalışma ve Türkiye ile coğrafi uyumluluk koşullarını sağlıyordu. Sabahki ölçümde aktiflik süreleri dolduğundan E5 karşılaştırması bu tarihsel gözlemi kullandı. Depodaki durum ve kontrol zamanları olduğu gibi korundu. Bu deneyde yürürlükte olan altı saatlik hedefle sonraki izinli geçiş 06.15.26,085870 TSİ idi. Saklanan 100 sağlayıcı onayının zamanı 00.15.25 TSİ olduğundan altı saatlik onaylar sonraki hedefin 1,085870 saniye öncesinde doldu. Eski %90 yenileme eşiği dört saatlik geçişte bu ilanları seçmeyecekti. Bu gözlem, güncel dört saatlik hedefin ve ileriye bakan seçimin gerekçesidir.

Senkronizasyondan bir saniye sonrasına ayarlı doğrulama saatiyle aynı dosyada ikinci çağrı yeniden oynatıldı. Sonuç `deferred`, HTTP denemesi ve transport çağrısı sıfırdı. Bu kontrol ve sonraki E5 ölçümleri sırasında Jobicy’ye yeni istek gönderilmedi. Dosya boyutu geçiş sonunda 1.093.632 bayt, 20 gerçek ilan vektörü yazıldıktan sonra 1.126.400 bayttı. SQLite bütünlük ve yabancı anahtar kontrolleri geçti. [Gerçek E5 ve sıralama ölçümleri](EMBEDDING_CACHE.md)

## Task 13

`JobRepository.fresh_snapshot()` izinli kayıt sayısını ve taze aktif ilan akışını tek okuma işleminde sağlar. Öneri servisi coğrafya ve diğer katı filtrelerden sonra bütçeyi uygular. Sıralama sonrası yeni bir anlık okumada kimlik veya içerik değişikliği tespit edilirse `pool_changed` döner. [Havuz seçimi ve güncellik](RECOMMENDATION_SERVICE.md)
