# 17-E · Rol ve kıdem kanıtı doğrulaması

15 Aralık 2026 · `feature/role-seniority-matching` · Başlangıç `1e54e14`

## RW03 ve RW04

Altı yerel tanılama arşivindeki 60 öneri 49 farklı ilan kimliğine karşılık geliyor. 60 önerinin tamamında `ROLE_UNKNOWN` vardı. Sağlayıcı 29 öneriyi Senior, 4 öneriyi Director, 26 öneriyi Any ve bir öneriyi Entry-Level, Junior olarak etiketledi. Bir öneride pozitif sayısal deneyim alt sınırı bulunuyordu. 40 öneri yalnızca bilgi getirmeye dayanıyordu, 19 önerinin beceri şartları değerlendirilebiliyordu. Arşivler önceki uygulamanın inceleme kaydı olarak yerelde korundu.

Legacy rol kataloğu başlığın tamamını eşleştiriyordu. Önek ve ekip eki bulunan bir başlık, katalogda çekirdek rol mevcut olsa bile eşleşmiyordu. Bazı Engineer ve Developer biçimleri ayrıca katalogda yoktu. Deneysel 1.1.0 ve 1.2.0 profillerinin önek çıkarma ve sınırlı uzmanlık eki tekniği yol gösterdi. Güncel üretim yorumlayıcısı ortak kataloğa dayanıyor ve iki araştırma profilinin kendi başlık çözümleyicileri kendi puanlamalarında çalışıyor. Bu profillerin sonuçları da rol kanıtı taşıyor. Geçmiş çalışmaların yöntem ve metrikleri özgün kaynak sürümlerine aittir.

## Başlık kararı

Özgün başlık görüntülenir ve kanıtta tutulur. Tam katalog eşleşmesinden sonra ayrıştırıcı sınırlı bir kıdem öneki veya son eki ve yapılandırılmış bir başlık eki dener. Tam sözcük sınırları, katalog eşleşmesi ve sonlu aile kuralları uygulanır. İzinli son ekler arasında ekip veya platform adı, açık uzaktan çalışma veya konum ibaresi, dik çizgi veya @ ile ayrılmış kuruluş adı ve “Operations” bulunur. İkinci bir meslek adı veya yoruma açık bileşik ifade varsa sonuç belirsizdir. Desteklenmeyen rol bilinmiyor olarak kalır.

| Başlık | Sonuç |
| --- | --- |
| Senior Backend Engineer \| Example Company | Backend Developer, başlık kıdemi Senior |
| Full-Stack Engineer | Full Stack Developer |
| Software Engineer (Senior) | Software Engineer, başlık kıdemi Senior |
| Kıdemli Backend Geliştirici | Backend Developer, başlık kıdemi Senior |
| Mobil Uygulama Geliştiricisi | Mobile Developer |
| Staff Machine Learning Engineer | Machine Learning Engineer, başlık kıdemi Staff |
| Lead Backend Engineer | Rol bilinmiyor, başlık kıdemi Lead |
| Director of Engineering | Rol bilinmiyor, başlık kıdemi Director |
| Backend Developer and Product Manager | Rol belirsiz |
| Web Frontend Engineer — JS, CSS, React, Flutter | Rol belirsiz |
| Software Engineering Recruiter | Rol bilinmiyor |

`RoleEvidence` özgün başlığı, kanonik kimliği, iki dilde görüntüleme adını, durumu, yöntemi, kaynağı ve neden kodunu taşır. Adayın hedef rolü ve mevcut `ROLE_*` karşılaştırması ayrı alanlardır.

## Kıdem ve deneyim

Kıdem kanıtı başlıktaki seviyeleri, sağlayıcının özgün etiketini ve çözümlenen seviyesini, varsa yapılandırılmış staj türünü ve karar durumunu saklar. “Any” ve tanınmayan sağlayıcı etiketleri belirsiz bilgi olarak kalır. Tek bilinen seviye kullanılır. Birden çok kaynak aynı seviyeyi destekleyebilir. Seviyeler ayrışırsa kanıtlar görünür ve çözümlenen değer boş kalır. Staff, Principal, Lead, Manager ve Director ayrı kategorilerdir. Lead ve yönetim görevleri katılımcı rollerine indirgenmez.

Sayısal deneyim bileşeni mevcut tanınan genel alt sınırı ve adayın sayısal deneyimini kullanır. İki yıl ve üç yıllık alt sınır yaklaşık 0,666667 üretir. Sıfır yıl açık bir değerdir. Aday deneyimi bilinmiyorsa veya ilanda değerlendirilebilir alt sınır yoksa bileşen yoktur. Teknolojiye özgü süre genel alt sınıra dönüştürülmez. Kıdem ifadesinden yıl veya deneyim skoru türetilmez.

## Arayüz, filtre ve tanılama

**İş tercihleri** ekranındaki **Kıdem seviyeleri** seçimi İngilizce ve Türkçe kullanılabilir. Varsayılan boş seçim, diğer filtrelerden geçen tüm ilanlara açıktır. Bir seviye seçildiğinde yalnızca eşleşen bilgi kabul edilir. **Kıdemi bilinmiyor** seçeneği belirsiz seviyeyi açıkça kapsar. Çelişkili kanıt açık filtre varken elenir ve bilinmeyen sayısına yazılmaz. Filtre, mevcut izin, tazelik, coğrafya ve istihdam koşullarından sonra, sıralama bütçesinden önce uygulanır. Tercih değişikliği önceki sonucu geçersiz kılar. Sıralama mevcut onay ve üretme adımlarından sonra çalışır. İlan kaynağı sorgu parametreleri kıdem filtresinden bağımsızdır.

**Eşleşme ayrıntıları** özgün ilan başlığına ek olarak kanonik rolü, tanıma durumunu, adayın hedef rolünü ve rol karşılaştırmasını gösterir. Başlık ve sağlayıcı kıdemi, varsa staj türü kanıtı, çözümlenen seviye ve çelişki ayrı gösterilir. Sonuç kalmazsa arayüz kıdem seçimine dönmeyi önerir. Yeni aday yükleme ve temizleme işlemleri tercihi sıfırlar. Başka oturumlardaki tercih korunur.

Tanılama şeması 1.0 ek alanlarla devam eder. `recognized_role` desteklenen başlıkta İngilizce kanonik görünen adı, bilinmeyen veya belirsiz durumda `null` taşır. `role_evidence` kimlik, adlar, durum, yöntem ve kaynağı ekler. `role_code` aday ve ilan rolü karşılaştırması olarak kalır. Yeni `seniority` nesnesi başlık ve sağlayıcı kanıtını korur. `seniority_compatibility` ve `seniority_levels` karar ile seçimi gösterir. `seniority_excluded`, `seniority_unknown` ve `seniority_conflicting` sayaçları önceki filtreleri geçen kayıtlar üzerinden hesaplanır. İndirme mevcut kanıtı kullanır ve yerel havuzun güncelliğini denetler. ZIP bütünlüğü ve CSV hücre koruması sürer.

## Sentetik başlık karşılaştırması

Etiketler üretim değişikliğinden önce dosyaya kaydedildi. Ayrı geliştirme ve karşılaştırma girdileri kullanıldı. İlk çalıştırmada 51 başlık regresyonunun 23'ü başarısız oldu. Aşağıdaki karşılaştırmada katalog çözümleyicisi ve güncel yorumlayıcı aynı 16 başlığı işledi. Doğru rol kararı, beklenen kimliğin atanmasını veya etiketli bilinmeyen ve belirsiz başlıklarda atama yapılmamasını kapsıyor. Kapsama, rol atanan örneklerin payıdır.

| Ölçüm | Katalog | Güncel |
| --- | ---: | ---: |
| Doğru rol kararı | 8/16 | 16/16 |
| Yanlış atanan rol | 0 | 0 |
| Bilinmeyen | 14 | 4 |
| Belirsiz | 0 | 2 |
| Rol atanan ve doğru | 2 | 10 |
| Kapsama | %12,5 | %62,5 |
| Açık etiketli rol doğruluğu | %50 | %100 |
| Başlık kıdemi doğruluğu | Başlık kıdemi üretilmiyordu | 16/16 |
| Yönetimden katılımcı rolüne yanlış eşleme | 0 | 0 |

Etiketler ve başlıklar [sentetik değerlendirme dosyasında](../tests/fixtures/planning/synthetic_job_titles.json) yer alır. Örnek sayısı sınırlıdır. Canlı ilan kapsamı ve aday ile ilan uyumu bu ölçümlerden çıkarılamaz.

## Öneri servisi karşılaştırması

Aynı iki yıllık Backend adayı, 10 sentetik ilan, aynı TF-IDF ve aynı test kodlayıcısı kullanıldı. Önceki rol kararını izole etmek için ilk istekte özgün katalog çözümleyicisi çağrıldı. İkinci istek güncel başlık yorumunu kullandı. Her iki istek de kıdem seçimi olmadan aynı 10 ilanı değerlendirdi.

| İlan | Rol puanı önce → sonra | Kullanılabilir ağırlık önce → sonra | Etkin rol ağırlığı önce → sonra | Göreli puan önce → sonra |
| --- | --- | --- | --- | --- |
| Junior Backend Developer | Boş → 1 | 0,50 → 0,55 | 0 → 0,090909 | 1,00 → 1,00 |
| Senior Backend Engineer | Boş → 1 | 0,60 → 0,65 | 0 → 0,076923 | 0,875000 → 0,884615 |
| Frontend Software Engineer (Design Team) | Boş → 0 | 0,50 → 0,55 | 0 → 0,090909 | 0 → 0 |

İlk iki sıra bu örnekte aynı kaldı. Sekiz ilanda kanonik rol kanıtı oluştu. Backend örneklerinde açıklama `ROLE_UNKNOWN` yerine `ROLE_EXACT_MATCH`, Frontend örneğinde `ROLE_DIFFERENT` gösterdi. Senior Backend ilanının sayısal deneyim bileşeni 0,666667 kaldı. Ayrıca bağımsız Junior filtre isteğinde uygun havuz 10'dan 3'e düştü. Junior başlıklı ve Senior etiketli Flutter ilanı elendi. Kıdem filtresi rol uyuşmasını da zorunlu kılmadığı için başka roller havuzda yer alabildi.

Legacy bileşen ağırlıkları 0,50 / 0,35 / 0,10 / 0,05 ve Weighted RRF ayarları 0,40 / 0,60, k = 10 olarak kullanıldı. Daha fazla bileşen değerlendirildiğinde etkin ağırlıklar ve göreli sıra değişebilir.

## Yerel E5 doğrulaması

Dört kurgusal CV, 10 ilanlık geçici SQLite havuzu ve modelin makinedeki onaylı ağırlıkları kullanıldı. İlanlar demo verileriyle kuruldu ve servis yalnızca yerel veriyle çalıştı.

| Aday | Kıdem seçimi | Uygun ilan | İlk öneri |
| --- | --- | ---: | --- |
| Backend EN, 2 yıl | Tümü | 10 | Junior Backend Developer |
| Frontend EN, 1 yıl | Junior | 3 | Frontend Software Engineer (Design Team) |
| DevOps TR, 3 yıl | Senior | 2 | Kıdemli DevOps Mühendisi |
| Mobil TR, 0 yıl | Junior ve bilinmeyen | 5 | Flutter Developer (Core Team) |

Dört istekte birinci ilanın rol puanı 1 oldu. Staff Mobile Engineer örneğinde sayısal deneyim alt sınırı ve deneyim skoru boştu. TF-IDF kimliği `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`, E5 revizyonu `614241f622f53c4eeff9890bdc4f31cfecc418b3` ve çalışma zamanı kimliği `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953` doğrulandı. Dış ağ devre dışıydı. Senkronizasyon girişimi sayısı sıfırdı.

Streamlit AppTest, dört gerçek E5 sonucunu aynı kartlarda İngilizce ve Türkçe gösterdi. Bellekte oluşturulan dört ZIP'te SHA-256 değerleri, öneri sırası, tam hassasiyetli skor, rol tanıma durumu, kıdem kanıtı, tercih ve eleme sayacı doğrulandı. Arayüz denetimi Streamlit test çalıştırıcısı üzerinden yapıldı.

## Regresyon ve tarihsel bütünlük

Başlangıçta çalışma ağacı temizdi ve önceki regresyon tabanı 1.437 testti. Bu görev 79 başlık, kıdem ve sayısal deneyim vakası, 7 servis vakası ve 1 Streamlit oturum vakası ekledi. Hedefli çalıştırmalarda 688 arka uç ve 70 arayüz ve tanılama testi geçti. Tam çevrimdışı koleksiyon 12,91 saniyede 1.524 test topladı. Tam çalıştırmada 1.524 test 216,70 saniyede geçti. Başarısız ve atlanan test sayıları sıfırdı. Koleksiyon, test, Ruff, `pip check`, `git diff --check` ve `git diff --cached --exit-code` çıkış kodu 0 verdi. Dış ağ denetimi sıfır girişim kaydetti. Eklenen Python yorum belirteci sayısı sıfırdır.

Aşağıdaki işlemler korunan tarihsel kaynak ve Python ortamında çalıştırıldı. Değerler çıkış kodlarıdır.

| Doğrulama | Önce | Sonra |
| --- | ---: | ---: |
| Özgün model kalitesi, `verify-original` | 0 | 0 |
| 15-B.1 manifesti, `verify` | 0 | 0 |
| Dondurulmuş keşifsel sonuç, `verify` | 0 | 0 |
| Bağımsız geri yükleme, `verify_restored.py` | 0 | 0 |

Tarihsel değerlendirme değerleri özgün uygulama sürümüne aittir. Özel veri üzerinde yalnızca doğrulama işlemleri yürütüldü. [Tarihsel doğrulama prosedürleri](HISTORICAL_REPRODUCIBILITY.md)

## Karar ve sınırlar

RW03 doğrulanmış başlıklar kapsamında kapatılabilir. Yorumlayıcı sonlu takma adlar, ayırıcılar ve kıdem kalıplarıyla çalışır. Açık konum veya ekip biçimi olmayan ekler, bazı birleşik başlıklar ve katalog dışında kalan meslekler bilinmeyen ya da belirsiz kalabilir.

RW04 kapsamında kıdem kanıtı, kaynak çelişkileri, iki dilli görünüm ve adayın açık filtresi tamamlandı. Gerçek aday ve ilan uyumu için karar açık kalır. Orijinal raporların 224 ilanlık havuzu yeniden çalıştırılmadı. Sentetik karşılaştırma ve yerel E5 denemeleri bu sınırlı girdiler üzerinde uygulama davranışını doğrular.
