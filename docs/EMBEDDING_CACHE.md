# Kalıcı ilan embedding önbelleği

Aynı ilan havuzuyla çalışan süreçler, önceden doğrulanmış ilan vektörlerini SQLite dosyasından okuyabilir. Task 08’in `SemanticEncoder` sınıfı, yerel E5 arka ucu, metin hazırlama, parçalama, havuzlama ve normalizasyon adımları kullanılır. Varsayılan bellek içi ilan önbelleği de kullanılabilir.

## Kimlik ve veri biçimi

SQLite anahtarı ilan kimliği, UTF-8 metnin SHA-256 özeti ve `encoder.model_id` bileşimidir. Tablo yalnızca ilan dokümanı için kullanılır. `job_passage`, başlık ve açıklamayı mevcut semantik ön işlemden geçirir. Maaş, şirket, sorgu, yayın ve alınma zamanı bu metnin parçası değildir. `passage:` öneki ve token pencereleme mevcut parçalama adımında uygulanır.

`model_id` Task 08’in yetkili parmak izidir. Model adı ve revizyonu, ön işleme sürümü, normalizasyon, cihaz, parça boyu, örtüşme ve birleştirme stratejisi dahil yapılandırmayı, arka uç türünü ve gerçek modelin çalışma zamanı bağımlılıklarını kapsar. Task 12 ayrıca yerel `tokenizers` kitaplığının sürümünü bu mevcut parmak izine dahil eder. Ortam değiştiğinde eski vektörler yeniden kullanılmaz. Yerel model yükleyicisi revizyona ait tokenizer ve ağırlık dosyalarını doğrular. Onaylı model `intfloat/multilingual-e5-small`, revizyon `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Canlı depoda sahte arka uçla hesaplama reddedilir. Testler geçici demo dosyaları kullanır.

Vektör birim L2 normlu 384 adet little-endian float32 değerdir. BLOB uzunluğu 1.536 bayttır. Satırda boyut, veri tipi, parça sayısı, ham baytların SHA-256 özeti, oluşturulma ve erişim zamanları bulunur. Okuma uzunluğu, tipi, boyutu, sonlu değerleri ve birim normu denetler. Normda mutlak tolerans `1e-5` değeridir. Pickle veya çalıştırılabilir serileştirme kullanılmaz.

## Okuma, yazma ve geçersizleştirme

```python
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.storage.database import Database, load_config
from careermatch.storage.embedding_cache import SQLiteJobCache
from careermatch.storage.repository import JobRepository

repo = JobRepository(Database(load_config()))
cache = SQLiteJobCache(repo)
encoder = SemanticEncoder(batch_cache=cache)
jobs = tuple(item.listing.job for item in repo.list_jobs(20, fresh_active=True))
documents = encoder.encode_jobs(jobs)
metrics = cache.metrics
```

`HybridRanker` aynı kodlayıcıyı alır. Toplu sorgu önce tüm kimlikleri dosyadaki güncel girdi özetleriyle eşler. İsabetleri doğrular, bozuk girdileri kaldırır ve yalnızca eksikleri mevcut E5 kodlama yoluna gönderir. Vektörler her zaman istek sırasıyla döner. Sayaçtaki `encoder_calls`, gerçek arka uç `encode` çağrısı sayısıdır. Çok parçalı ilanlar ve batch boyutu nedeniyle bu sayı eksik ilan sayısından farklı olabilir. `metrics` son hazırlama çağrısının bağlama özel ölçümüdür.

SQLite yazma kilidi hesaplama sırasında serbesttir. Son yazma, aynı ilan kimliğini ve girdi özetini, kaynağın iznini ve ilanın açıkça kapanmadığını tekrar kontrol eder. Bu arada içerik değişmişse eski vektör yazılamaz. Başlık veya açıklama girdi özetini değiştirirse o ilanın eski vektörleri kaldırılır. Salt metadata güncellemesi özeti korur. Model veya yapılandırma değişikliği ayrı anahtar üretir. Eski model girdileri yerel kapasite sınırına tabidir. Kapanışta vektörler kaldırılır. İlanın süresi dolduğunda veya kaynak izni geri çekildiğinde bağlı satırlar da silinir.

Bilinen bir parmak iziyle `cache.lookup(jobs, model_id)` yerel model yüklemeden doğrulanmış vektörleri okuyabilir. `cache.inspect()` modeli yüklemeden girdileri sayar ve bütünlüğü denetler. Bozuk satır sonraki toplu kullanımda silinir ve ihtiyaç varsa yeniden hesaplanır. Adayın `encode_candidate` yolu bu tablonun dışında kalır. Kalıcı isabetler aday çıkarımının veya modelin ilk yüklenme süresinin yerine geçmez.

## Gerçek E5 ile çevrimdışı kontrol

`python scripts/check_embedding_cache.py --real-model --synthetic` dört bağımsız sentetik ilanı geçici demo veritabanında ve gerçek yerel E5 ile işledi. Ağ model doğrulaması boyunca kapalıydı. İlk hazırlamada 4 eksik, 0 isabet, 1 arka uç çağrısı ve 4 yazım ölçüldü. Veritabanı yeniden açılınca 4 isabet, 0 eksik ve 0 ilan kodlama çağrısı görüldü.

| Süre, saniye | İlk hazırlama | Yeniden açılmış dosya |
|---|---:|---:|
| İlanları okuma ve yerel seçim | 0,003487 | 0,003469 |
| Vektör araması ve doğrulama | 0,001551 | 0,010264 |
| E5 ilan hesaplaması | 0,042776 | 0 |
| Vektör yazımı | 0,012979 | 0 |
| Toplam vektör hazırlama | 0,057643 | 0,010518 |

Model yüklemesi ayrı ölçüldü ve 6,614738 saniye sürdü. Her iki hazırlamanın süre sınırları aynıdır. Task 11’in sabit sentetik adayı ve tercihleriyle dört sonucun semantik değerleri, hibrit bileşenleri, son puanları, sıraları ve kanıt değerlendirmeleri doğrudan hesaplamayla birebir aynıydı. En büyük mutlak vektör farkı 0 idi. Bu kontrol önbellek doğruluğunu ölçer. Etiketli öneri kalitesi Task 15’in kapsamındadır.

Canlı havuz için `python scripts/check_embedding_cache.py --real-model` komutu depodan en fazla 20 yakın zamanda aktif doğrulanmış, Türkiye ile coğrafi olarak uyumlu uzaktan ilanı seçer. Yeni Jobicy isteği göndermez. Veri kümesi değişirse veya kullanım süresi dolarsa doğrulama bunu bildirir. İlk çalıştırmanın gerçekten soğuk olup olmadığı, ölçülen isabet ve eksik sayılarından anlaşılır. [Depo ve canlı doğrulama](JOB_STORAGE.md)

## Gerçek Jobicy ilanlarıyla soğuk ve sıcak önbellek

26 Kasım 2026’da son tamamlanan geçişin bitiş zamanı ile o geçişte aktif ve Türkiye için uygun bulunan 45 uzaktan ilanın ilk 20’si seçildi. Seçim yayın zamanı azalan ve eşitlikte kimlik artan depo sırasını kullandı. Sabah saatindeki gerçek güncellik sorgusu sıfır aktif ilan döndürüyordu. Geçiş zamanı yalnızca deney grubunun seçimi için kullanıldı. Önbellek yazımları gerçek çalışma saatiyle yapıldı ve aday bellekte işlendi.

| Ölçüm | Boş önbellek | Aynı süreçte dosya yeniden açılınca | Yeni Python sürecinde ilk okuma |
|---|---:|---:|---:|
| İstenen ilan | 20 | 20 | 20 |
| İsabet / eksik | 0 / 20 | 20 / 0 | 20 / 0 |
| E5 ilan kodlama çağrısı | 5 | 0 | 0 |
| Yeniden hesaplanan / yazılan vektör | 20 / 20 | 0 / 0 | 0 / 0 |
| Veritabanı okuma ve ilan seçimi, s | 0,107007 | 0,164448 | 0,126627 |
| Önbellek arama ve doğrulama, s | 0,033686 | 0,043942 | 0,057971 |
| İlan kodlama, s | 10,884396 | 0 | 0 |
| Vektör yazma, s | 0,016805 | 0 | 0 |
| Toplam vektör hazırlama, s | 10,944419 | 0,055898 | 0,069610 |

Modelin ilk süreçte yüklenmesi 9,743615 saniye, yeni süreçte yüklenmesi 9,048597 saniyeydi. Tablodaki vektör hazırlama süreleri model yükleme ve ilan seçimi sonrasında başlar. 10,944419 / 0,055898 oranı (yaklaşık 196 kat) yalnızca bu 20 ilanın vektörlerini hazırlama adımına aittir. Aday çıkarımı sıralama karşılaştırması sırasında çalıştı. Bu deneyde aday çıkarımı ve tüm öneri akışı için ayrı süre ölçülmedi. Her iki süreçte de doğrudan hesaplanan matris ile kalıcı önbellekten alınan matrisin en büyük mutlak farkı 0 çıktı. Aynı sentetik aday için 20 ilanın kimlik sırası, semantik benzerlikleri, hibrit bileşenleri, son puanları ve kanıt değerlendirmeleri birebir eşleşti. Son bütünlük denetiminde 20 vektörün tamamı geçerliydi.

## Task 13

Task 13 canlı çalıştırmasında 47 ilanın 20 vektörü mevcut önbellekten geldi. 27 yeni vektör sekiz backend çağrısında hesaplandı. Aynı süreçteki tekrar 47 isabet ve sıfır ilan kodlama çağrısı üretti. Aday vektörü her iki istekte de yeniden hesaplandı. [Süreler ve tam yeniden hesaplama karşılaştırması](RECOMMENDATION_SERVICE.md)
