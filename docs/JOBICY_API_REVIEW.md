# Jobicy API ve kullanım koşulları

İnceleme tarihi **25 Kasım 2026**. Özgün kaynaklar [geliştirici belgesi ve adil kullanım](https://jobicy.com/jobs-rss-feed#fair-use), [OpenAPI JSON](https://jobicy.com/api/openapi.json), [resmî API deposu](https://github.com/Jobicy/remote-jobs-api) ve [entegrasyon örnekleri](https://github.com/Jobicy/jobicy-api-examples).

## Erişim ve istek kapsamı

Ücretsiz ve anahtarsız `GET https://jobicy.com/api/jobs`, son yedi günde yayımlanmış ve yayından beri en az üç saat geçmiş uzaktan çalışma ilanlarını getirir. `count`, `geo` ve `industry` birlikte kullanılabilir. Sonraki sayfanın `nextCursor` değeri aynı filtrelerle ve URL kodlamasıyla aktarılır. Cursor ilk istekten itibaren 24 saat geçerlidir. `jobCount` yalnızca o sayfanın kayıt sayısıdır. [Geliştirici belgesi](https://jobicy.com/jobs-rss-feed)

`GET /api/jobs?get=locations` coğrafya için `locations[].geoSlug`, `get=industries` sektör için `industries[].industrySlug` döndürür. İki canlı taksonomi isteğinde kullanılan Türkiye, Anywhere, EMEA, Europe, USA, APAC ve Software Engineering ile Data Science slug’ları doğrulandı. Gönderilen slug’lar ile ilan üzerinde dönen okunabilir `jobGeo` değeri farklı amaçlara sahip. [OpenAPI](https://jobicy.com/api/openapi.json)

`GET /api/jobs/status?ids=...` çağrısı en çok 100 pozitif ilan numarası alır. `count` istenen benzersiz numaraları sayar, `checkedAt` sorgu zamanıdır. Durum `active`, `closed` veya `unknown` olabilir. Akıştan çıkmak kapanma kanıtı oluşturmaz. Durum sorgusu Jobicy ilan durumunu gözler. [Durum uç noktası](https://jobicy.com/jobs-rss-feed#status)

Aynı IP için iki istek başlangıcı arasında en az bir saniye bırakılmalı. Sayfalar, yeniden denemeler, taksonomi ve durum sorguları aynı kotayı paylaşır. Otomatik senkronizasyon en sık saatte bir başlatılabilir. 429 ve bekleme başlığı bulunan 503 için `Retry-After` uygulanır. [Hız sınırları](https://jobicy.com/jobs-rss-feed)

## Kullanım hakları ve yükümlülükler

| Kullanım | Mevcut inceleme |
|---|---|
| Alım ve ürün içinde gösterim | Olağan entegrasyonlarda tekil onay olmadan kullanılabilir. Jobicy açıkça kaynak olarak gösterilmeli ve verilen Jobicy ilan URL’si korunmalı. |
| Yerel AI işleme ve türetilmiş çıktılar | Beceri ve gereksinim çıkarımı, eşleşme puanı ve açıklama üretimi adil kullanım kapsamında. |
| Saklama ve önbellek | Adil kullanım belirli bir genel saklama süresi koymuyor. Kapalı ilanlar aktif sonuçtan çıkarılmalı ve saklanan kapalı ilanlar doğruca işaretlenmeli. Durum yanıtı için belgelenmiş kamu önbellek tazeliği 60 saniye. |
| Saklanan türetilmiş veriler | İşleme sonucu oluşan analizler ayrı bir saklama süresi sınırı olmadan kullanılabilir. Kalıcı embedding tasarımı Task 12’de ele alınacak. |
| Model eğitimi | Genel amaçlı model eğitimi ve dağıtımı için ayrı bir izin sonucu çıkarılmadı. Canlı kayıtlar bu görevde eğitim verisine girmedi. |

Yanıltıcı ilan veritabanı ve spam üretimi yasaktır. Ücretsiz erişimde kaynak bağlantısı Jobicy’ye gider. Doğrudan ATS bağlantıları ayrı ticari API kapsamındadır. Bu entegrasyon başvuru göndermeden ilan keşfi ve yerel sıralama yapar. [Jobicy adil kullanım ve SSS](https://jobicy.com/jobs-rss-feed#fair-use)

## Belgeler arasındaki farklar

Web belgesi sayfa başına 100 ilan söyler. İncelenen OpenAPI 2.2.19 ve GitHub README 200 üst sınırını gösterir. Canlı API 2.2.22 bildirdi. İstemci 100 üst sınırını uyguluyor. Web sayfası `tag` için başlık aramasını belgeler. İstemci bu alanı kullanmadığı için sıralama arama davranışındaki belgesel farklara bağlı değil. Kod deposunun lisansı ayrıca iş ilanı içeriğindeki kullanım koşullarından ayrı değerlendirilir. [Web belgesi](https://jobicy.com/jobs-rss-feed) · [OpenAPI](https://jobicy.com/api/openapi.json) · [GitHub](https://github.com/Jobicy/remote-jobs-api)

## Task 12 saklama incelemesi

Jobicy’nin kamuya açık API kullanım koşulları normalleştirilmiş ilanların yerel saklanmasına, olağan AI analizine ve türetilmiş çıktıların yeniden kullanımına izin veriyor. CareerMatch bu kapsamda yalnızca ilan vektörlerini saklar. Gösterimde Jobicy atfı ve özgün Jobicy ilan bağlantısı korunur. Kapalı ilanlar aktif havuzdan çıkarılır. Saatlik geçiş sınırı ve IP başına ortak istek aralığı geçerlidir. Otuz günlük yerel saklama uygulamanın kaynak sınırıdır. İnceleme genel model eğitimi veya dağıtımı için izin tespit etmedi. [Jobicy adil kullanım koşulları](https://jobicy.com/jobs-rss-feed#fair-use) · [Depo politikası](JOB_STORAGE.md)
