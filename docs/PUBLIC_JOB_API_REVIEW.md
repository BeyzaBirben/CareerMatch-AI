# Herkese açık ilan API'lerinin kullanım incelemesi

İnceleme tarihi **25 Kasım 2026**. Pano kimliği, API erişimi ve içerik kullanım izni ayrı ayrı değerlendirildi. Jooble REST erişimi sağlanamadığı için Task 10, şirketlerin yayımladığı ilanları belgelenmiş Lever ve Greenhouse uçlarından almaya odaklanır.

## Lever

Lever, yayımlanmış ilanların üçüncü taraflarca alınabileceğini Postings API belgelerinde belirtir. Sunucu tarafındaki listeleme isteği global kurulumda `https://api.lever.co/v0/postings/{site}`, AB kurulumunda `https://api.eu.lever.co/v0/postings/{site}` adresine gider. JSON için `mode=json`, sayfalama için `skip` ve `limit` kullanılır. Tam metin arama ve şirket içi ilanlar bu API'nin kapsamı dışındadır. Belgedeki saniyelik uygulama gönderme sınırı POST istekleri içindir. Projedeki GET istek sınırları yerel politikalardır. [Postings API](https://github.com/lever/postings-api#api-methods)

Lever müşteri koşulları siparişe bağlı SaaS kullanımını ve hizmetin devrini sınırlar. Postings API'nin kamuya açık ilanları belgeleyen ifadeleri alım için sağlayıcı düzeyinde dayanak sağlar. İşverene özgü analiz, yeniden yayımlama, saklama veya eğitim hakkı bu ifadelerden çıkarılmadı. [Lever müşteri koşulları](https://www.lever.co/legal/terms-of-service)

## Greenhouse

`GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true` yayımlanmış iş ilanlarını `jobs` dizisinde döndürür. İçerik seçeneği tam açıklama, departman ve ofis alanlarını ekler. Liste için belgelenmiş sayfalama yoktur. GET kimlik doğrulaması istemez ve hız sınırı uygulanabilir. Ayrı Harvest API kimlik doğrulamalıdır. Ayrıntı uç noktasında belgelenen ilk yayın tarihi, liste alanı olarak varsayılmadı. [Job Board API](https://docs.greenhouse.io/job-board#list-jobs) · [Greenhouse API özeti](https://support.greenhouse.io/hc/en-us/articles/10568627186203-Greenhouse-API-overview)

Greenhouse kendi ilan panosundan özel kariyer sitesi oluşturmayı belgeler. Müşteri sözleşmesi hizmetin üçüncü taraflar yararına kullanımını ve aktarımını sınırlar. Bu belgeler CareerMatch'in başka işverenler adına ilanları topluca analiz etmesi için açık bir izin göstermedi. [Greenhouse müşteri sözleşmesi](https://www.greenhouse.com/uk/master-subscription-agreement)

## İncelenen panolar

İşveren sayfası ve sağlayıcının markalı kariyer panosu ilişkilendirildi. Katalogdaki `verified` bu kimlik kontrolünü ifade eder. API yanıtı veya açık ilan sayısı için ayrı doğrulama gerekir.

| İşveren | Sağlayıcı ve kimlik | Kimlik incelemesi | Canlı alım ve işleme |
|---|---|---|---|
| Trendyol | Lever global, `trendyol` | İşverenin kariyer sayfası Lever'e bağlantı veriyor. Markalı pano kimliği eşleşti. | Kapalı. İşverene özgü kullanım izni doğrulanmadı. |
| Midas | Lever global, `getmidas` | Lever'deki şirketin markalı işe alım sayfası ve Midas mühendislik alan adı eşleşti. | Kapalı. İşverene özgü kullanım izni doğrulanmadı. |
| Medsien | Greenhouse, `medsien` | Medsien kariyer bölümü ve Greenhouse'daki markalı pano eşleşti. | Kapalı. Üçüncü taraf alım ve yerel analiz izni doğrulanmadı. |
| Good Job Games | Greenhouse adayı, `goodjobgames` | İşverenin ilan sayfası bulundu. Doğrudan Greenhouse pano adresi inceleme aracında 404 verdi. Kimlik doğrulaması açık kaldı. | Kapalı. Kimlik ve kullanım koşulları bekliyor. |

[Trendyol kariyer sayfası](https://careers.trendyol.com/join-us) · [Trendyol Lever panosu](https://jobs.lever.co/trendyol) · [Midas Lever panosu](https://jobs.lever.co/getmidas) · [Midas Engineering](https://engineering.getmidas.com/) · [Medsien şirket sayfası](https://medsien.com/company?field=all) · [Medsien Greenhouse panosu](https://job-boards.greenhouse.io/medsien) · [Good Job Games ilan sayfası](https://www.goodjobgames.com/open-positions)

Üç pano için işveren kimliği teyit edildi. Dört pano kaydedildi ve dördü de kapalı. Hedeflenen 8–12 pano için ek işveren doğrulaması gerekiyor. Araştırmada görülen sayfalar API yanıtı olarak sayılmadı. Onaylı canlı API isteği yapılmadığından gerçek kayıt sayıları bilinmiyor.

İşveren tarafında Trendyol kariyer sayfasında telif bildirimi var. Medsien'in hukuk sayfası gizlilik, bildirim ve aday işleme belgelerini listeliyor. Good Job Games'in yayımladığı hizmet koşulları mağazalardan sunulan oyunları kapsıyor. İncelenen Midas işe alım ve mühendislik sayfalarında üçüncü taraf ilan işleme izni bulunmadı. Bu kaynaklar proje için işe alım ilanlarının üçüncü taraf alım ve yapay zekâ ile işlenmesine açık bir izin sağlamadı. [Trendyol kariyer sayfası](https://careers.trendyol.com/join-us) · [Medsien hukuk belgeleri](https://medsien.com/legal) · [Good Job Games hizmet koşulları](https://www.goodjobgames.com/terms/en) · [Midas Engineering](https://engineering.getmidas.com/)

## Kullanım sınırları

| Kullanım | Bu görevde uygulanan karar |
|---|---|
| Kamuya açık GET | Teknik erişim ayrı kaydedildi. Canlı uç nokta yalnızca etkin, kimliği doğrulanmış, alım ve işleme onayları bulunan pano için açılır. |
| Yerel eşleştirme | İşleme izni doğrulanan panoda yalnızca geçici bellekte yapılabilir. Sentetik kayıtlar çevrimdışı entegrasyonu doğrular. |
| Gösterim ve yeniden dağıtım | İşveren ve sağlayıcı koşulları ayrı incelenir. Mevcut CLI yalnızca toplu ölçüler ve özgün kaynak bağlantısı gösterir. |
| Ham yanıt ve açıklama saklama | Task 10 bellekte çalışır. Task 12 için saklama kapsamı, süre, silme ve atıf koşulları ayrıca doğrulanmalı. |
| Türetilmiş embedding saklama | İlan metni saklama izninden ayrı olarak doğrulanmalı. |
| Eğitim | Ayrı eğitim hakkı gerekir. Task 10 eğitim verisine sağlayıcı ilanı eklemez. |

Bir pano için kısıtlama doğrulanırsa ilgili izin `prohibited` olarak kaydedilir. Belgeli alım ve işleme onayı gelene kadar `unresolved` kullanılır. Kamuya açıklık ve API belgesi, işveren ilan metninin lisansı için ayrı inceleme gerektirir.

## Task 11 canlı kaynak

Jobicy’nin ücretsiz uzaktan iş akışı kendi adil kullanım koşullarıyla değerlendirildi. Kaynak atfı ve özgün Jobicy URL’si korunarak canlı alım ve yerel AI analizi doğrulandı. [Jobicy API incelemesi](JOBICY_API_REVIEW.md)
