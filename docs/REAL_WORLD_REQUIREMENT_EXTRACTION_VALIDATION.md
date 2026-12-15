# 17-F · İki dilli ilan gereksinimi ve deneyim kanıtı

15 Aralık 2026 · `feature/job-requirement-extraction` · Başlangıç `05dcf7f`

## RW05 ve başlangıç ölçümü

Önceki altı kurgusal adayın gerçek ilan tanılama raporlarında 60 önerinin 19'u beceri bakımından değerlendirilebiliyor, 41'i değerlendirilemiyordu. 57 öneri türü belirlenmemiş teknoloji ifadeleri taşıyor, yalnızca bir öneride pozitif sayısal alt sınır bulunuyordu. Bu raporlar önceki kaynağın mühendislik gözlemleridir. Mevcut 17-E tabanı için işlemden önce yeni sentetik pasajlar ve ayrı bir öneri deneyi kaydedildi.

Tarihsel yaklaşık F1 değerleri Legacy için 0,2063, deneysel 1.1.0 için 0,2205, deneysel 1.2.0 için 0,2326 idi. Bu değerler önceki kaynak ve etiketleme düzenine aittir. Aşağıdaki karşılaştırma yeni bir küçük sentetik veri kümesi kullanır.

## Doğrulanan nedenler

- Jobicy ve ortak ATS normalleştirmesi başlık, paragraf ve liste maddelerini satırlara dönüştürür. Örnekte görünür metin korunurken script içeriği atıldı. UTF-8 ve aynı saklanan metindeki konumlar doğrulandı. Sağlayıcı normalleştirmesinde üretim değişikliği gerekmedi.
- Önceki Legacy başlık sözlüğü “What you bring”, “Bonus points” ve “Teknik gereksinimler” gibi bölümleri kapsamıyordu. Nitelik bağlamı kaybolunca teknikteki doğru adlar bile sınıflandırılmadan kalıyordu.
- Yalın `or`, `veya` ve `ya da` bağlantıları tanınıyor, virgülle başlayan seçenek listelerinin bütünü kurulamıyordu. İç içe birleşimlerde önceki yorumlayıcı ayrı parçaları zorunlu sayabiliyordu.
- Önceki deneyim deseni sayısal yıl, dar bir genel alt sınır ifadesi ve belirli yakın sözcükler arıyordu. Ay, yazıyla belirtilen sayılar, aralık ve açık sıfır çoğu örnekte kayboluyordu. Tek bir teknolojiye özgü ifade başka bir cümledeki genel deneyimi de bastırabiliyordu. Bazı “at least … preferred” cümleleri zorunlu alt sınır üretiyordu.
- Bu nedenler sentetik girdilerde yeniden üretildi. Tarihsel canlı arşivler tam ilan metni taşımadığından her eksik alanın nedenini tek tek saptamak mümkün olmadı. Bazı ilanlarda açık şart bulunmayabilir.

## Beceri yorumu

Üretim Legacy, aynı taksonomi ve 17-D bağlam çıkarıcısının kanıt konumlarını kullanır. İngilizce ve Türkçe satır başlıkları bölüm bağlamı sağlar. Genel “Qualifications” ve “Genel nitelikler” altında yalnız başına listelenen teknoloji belirsiz kalır. Açık yerel zorunluluk ve tercih ifadeleri kapsamı belirler. Sorumluluklar, şirket, teknoloji yığını ve eğitim ifadeleri kendi bağlamında işlenir. Serbest teknoloji adı aday şartı sayılmaz. Yapılandırılmış sağlayıcı alanları mevcut yetki ve çelişki kurallarıyla işlenir.

| İlan metni | Kanıt |
| --- | --- |
| `Required qualifications: Python and SQL` | Ayrı iki zorunlu beceri |
| `What you bring: React, Angular or Vue.js` | Tek zorunlu alternatif grubu |
| `Şu teknolojilerden en az biri: React, Angular veya Vue.js` | Tek zorunlu alternatif grubu |
| `Docker experience is preferred but not required` | Tercih edilen Docker |
| `Kubernetes deneyim şartı aranmaz` | Zorunlu değil |
| `Kullandığımız teknolojiler: Kubernetes` | Şart kapsamı belirlenmemiş teknoloji |
| `Requirements: Python and (Java or Go)` | Ayrı belirsiz ifadeler |

Açık alternatif grubu, bir seçenek karşılandığında mevcut grup puanını bir kez alır. Python veya Java istenirken Python destekleniyorsa Java ayrı bir açık oluşturmaz. Eşleşme ayrıntıları ve beceri açığı sayfası aynı grup etiketlerini kullanır. Zorunlu ve tercih edilen gruplar için mevcut gözlenen kanıt ve ilan paydası korunur.

## Deneyim kanıtı

Yeni sözleşme genel ve teknolojiye özgü kapsamı, zorunlu ve tercih edilen türleri, açık deneyim şartı yokluğu ile belirsizliği ayrı taşır. Kaynak yapılandırılmış alan veya ilan açıklamasıdır. Yıl ve ay kaynak birimi saklanır. Karşılaştırma değerleri yıla dönüştürülür. Aralığın üst değeri görüntülenebilir. İlan uygunluğuna yeni bir üst sınır kuralı uygulanmaz.

| İfade | Kanıt |
| --- | --- |
| `A minimum of three years in backend development` | Genel alt sınır 3 yıl |
| `Between two and four years of experience` | Genel aralık 2–4 yıl |
| `Altı ay deneyim` | Genel alt sınır 0,5 yıl, kaynak birimi ay |
| `Tercihen 2 yıl deneyim` | Tercih edilen 2 yıl, puanlanabilir zorunlu alt sınır yok |
| `Deneyim şartı aranmaz` | Açık sıfır |
| `Python ile en az 2 yıl deneyim` | Python’a özgü 2 yıl, toplam aday deneyimiyle karşılaştırılamaz |
| `Five years of software development, including two years of AWS` | Genel 5 yıl ve bağımsız AWS kanıtı |
| `12 aylık sözleşme`, `40 hours per week`, `Founded in 2020` | Deneyim şartı çıkarılmaz |

Yalnız değerlendirilebilir zorunlu genel alt sınır puanlamaya gider. İki yıl ve üç yıllık alt sınır hâlâ 0,666667 verir. Açık sıfır mevcut skorlama dalıyla değerlendirilir ve bölme gerektirmez. Kıdem, beceri varlığı veya toplam yıldan teknolojiye özgü kıdem türetilmez.

## Üretim, araştırma ve dışa aktarma

Yeni yorumlayıcı Legacy üretim sıralamasında kullanılır. Deneysel 1.1.0 ve 1.2.0, önceki bölüm ve deneyim kurallarını kullanan araştırma tabanını paylaşır. Aday rolü, kıdem kanıtı ve isteğe bağlı kıdem filtresi mevcut servis yolundan geçer. Önceki araştırma profilleri yeni üretim kurallarına geçirilmedi. Mevcut TF-IDF, E5, Weighted RRF 0,40 / 0,60 ve k = 10, hibrit ağırlıklar 0,50 / 0,35 / 0,10 / 0,05 ve grup puanı matematiği korunur.

Eşleşme ayrıntıları zorunlu ve tercih edilen grupları, belirsiz ifadeleri, deneyim türünü ve uygulanabilirliği gösterir. Tanılama şeması 1.0'a `interpretation_version`, `experience` ve teknoloji deneyimi değerlendirme durumu eklenir. Arşivde açıklama alıntıları ve deneyim aralığı konumları bulunmaz. İndirme mevcut sonuçtan yapılır ve ek gereksinim yorumu, sıralama, çıkarım veya sağlayıcı isteği oluşturmaz.

## Sentetik karşılaştırma veri kümesi ve etiketleme

Karşılaştırma [sentetik pasaj dosyasında](../tests/fixtures/requirements/synthetic_comparison.json) yer alan 17 kısa ilan pasajıyla yapıldı (9 İngilizce, 8 Türkçe). Girdiler ve beklenen grup ile deneyim etiketleri üretim kodu değiştirilmeden önce kaydedildi ve 17-E tabanı ile 17-F uygulaması boyunca sabit tutuldu. Kural geliştirme sırasında [iki dilli gereksinim birim testleri](../tests/unit/hybrid/test_bilingual_requirements.py) ve [iki dilli deneyim birim testleri](../tests/unit/hybrid/test_bilingual_experience.py) kullanıldı; karşılaştırma seti üzerinde yinelemeli ayarlama yapılmadı. Etiketler yapay zekâ destekli sentetik mühendislik doğrulama etiketleridir ve bağımsız insan doğrulaması yerine geçmez.

## Önce ve sonra beceri çıkarımı metrikleri

Karşılaştırma [değerlendirme betiği](../scripts/check_requirement_extraction.py) ile iki dilli pasajlarda tam grup eşleşmesi üzerinden ölçüldü. `skills` metriği puanlanan `required` ve `preferred` gruplarını kapsar.

| Dil ve alt küme | Ölçüm | 17-E (Önce) | 17-F (Sonra) |
| --- | --- | ---: | ---: |
| Tümü (17 pasaj) | `skills` TP / FP / FN | 12 / 2 / 16 | 26 / 0 / 2 |
| Tümü (17 pasaj) | `skills` Precision / Recall / F1 | 0,8571 / 0,4286 / 0,5714 | 1,0000 / 0,9286 / 0,9630 |
| Tümü (17 pasaj) | Tam eşleşen pasaj (`skills`) | 6 / 17 | 16 / 17 |
| Tümü (17 pasaj) | Değerlendirilebilir beklenen / tahmin | 14 / 7 | 14 / 14 |
| Tümü (17 pasaj) | Doğru boş / kaçırılan | 2 / 8 | 3 / 0 |
| Tümü (17 pasaj) | `required` Precision / Recall / F1 | 0,8333 / 0,4545 / 0,5882 | 1,0000 / 0,9091 / 0,9524 |
| Tümü (17 pasaj) | `preferred` Precision / Recall / F1 | 1,0000 / 0,3333 / 0,5000 | 1,0000 / 1,0000 / 1,0000 |
| Tümü (17 pasaj) | `alternatives` Precision / Recall / F1 | 0,7500 / 0,3750 / 0,5000 | 1,0000 / 1,0000 / 1,0000 |
| Tümü (17 pasaj) | `uncertain` TP / FP / FN | 0 / 6 / 1 | 0 / 5 / 1 |
| İngilizce (9 pasaj) | `skills` TP / FP / FN | 5 / 2 / 8 | 13 / 0 / 0 |
| İngilizce (9 pasaj) | `skills` Precision / Recall / F1 | 0,7143 / 0,3846 / 0,5000 | 1,0000 / 1,0000 / 1,0000 |
| İngilizce (9 pasaj) | `required` / `preferred` / `alternatives` F1 | 0,5000 / 0,5000 / 0,6667 | 1,0000 / 1,0000 / 1,0000 |
| Türkçe (8 pasaj) | `skills` TP / FP / FN | 7 / 0 / 8 | 13 / 0 / 2 |
| Türkçe (8 pasaj) | `skills` Precision / Recall / F1 | 1,0000 / 0,4667 / 0,6364 | 1,0000 / 0,8667 / 0,9286 |
| Türkçe (8 pasaj) | `required` / `preferred` / `alternatives` F1 | 0,6667 / 0,5000 / 0,0000 | 0,9091 / 1,0000 / 1,0000 |

Zorunlu veya tercih edilen sınıfa yanlış yükseltilen beceri sayısı 17-E’de 2 iken 17-F’de 0 oldu.

## Önce ve sonra deneyim çıkarımı metrikleri

Deneyim kanıtı hem tüm yapılandırılmış `(scope, kind, minimum_years, maximum_years, unit, skills)` kayıtlarıyla hem de puanlamaya giren genel alt sınır (`minimum_years`) doğruluğuyla ölçüldü.

| Dil ve alt küme | Ölçüm | 17-E (Önce) | 17-F (Sonra) |
| --- | --- | ---: | ---: |
| Tümü (17 pasaj) | Yapılandırılmış deneyim TP / FP / FN | 1 / 1 / 16 | 15 / 3 / 2 |
| Tümü (17 pasaj) | Yapılandırılmış deneyim Precision / Recall / F1 | 0,5000 / 0,0588 / 0,1053 | 0,8333 / 0,8824 / 0,8571 |
| Tümü (17 pasaj) | `preferred_experience` F1 | 0,0000 | 1,0000 |
| Tümü (17 pasaj) | `specific_experience` Precision / Recall / F1 | — / 0,0000 / 0,0000 | 0,6667 / 1,0000 / 0,8000 |
| Tümü (17 pasaj) | Genel alt sınır doğru pasaj | 7 / 17 | 17 / 17 |
| Tümü (17 pasaj) | Doğru sayısal genel alt sınır / beklenen | 1 / 10 | 10 / 10 |
| Tümü (17 pasaj) | Yanlış sayısal genel alt sınır | 1 | 0 |
| Tümü (17 pasaj) | Doğru çekimserlik / beklenen | 6 / 7 | 7 / 7 |
| Tümü (17 pasaj) | Doğru açık sıfır / beklenen | 0 / 2 | 2 / 2 |
| İngilizce (9 pasaj) | Yapılandırılmış deneyim F1 / genel alt sınır | 0,1818 / 5 / 9 | 0,8421 / 9 / 9 |
| Türkçe (8 pasaj) | Yapılandırılmış deneyim F1 / genel alt sınır | 0,0000 / 2 / 8 | 0,8750 / 8 / 8 |

## Kalan yanlış pozitifler, yanlış negatifler ve etiket ayrışmaları

Sabit 17 pasajlık sette beş kayıt referans etiketlerle bire bir örtüşmemiştir; bunların hiçbiri yanlış zorunlu beceri veya yanlış sayısal genel deneyim üretmemektedir:

- `tr-arsiv`: `Genel nitelikler` başlığı altındaki `SQL ve Pandas bilgisi` referans etikette `required` işaretliydi; 17-F belirsizlik politikası uyarınca genel başlığı tek başına zorunluluk kanıtı saymayıp `uncertain` bıraktı (`required` FN: 2).
- `en-shift`: `Python and (SQL or Redis)` iç içe parantezli ifadesi referansta tek `uncertain` üçlü grup iken 17-F üç ayrı `uncertain` birim olarak ayırdı (`uncertain` FP/FN etkisi).
- `en-book`: `React experience is not required.` tümcesi `("specific", "not_required", 0.0, None, None, ["React"])` ek kaydı üretti; genel alt sınır yine `None` korundu (`specific_experience` FP: 1).
- `en-school` ve `tr-kitap`: `No prior experience required.` ile `Deneyim şartı aranmaz.` ifadelerinde açık birim sözcüğü olmadığı için `unit=None` üretildi (referansta `years`); puanlanabilir genel sıfır (`0.0`) her ikisinde de doğru korundu.

## Kontrollü öneri servisi ve beceri açığı karşılaştırması

Aynı 17 sentetik ilanlık geçici SQLite havuzu, aynı dört kurgusal aday, aynı TF-IDF (`16051c45...`) ve aynı ağırlıklar (`0.50 / 0.35 / 0.10 / 0.05`, RRF `0.40 / 0.60`, `k = 10`) ile 17-E (`SyntheticBackend`) ve 17-F (`SyntheticBackend` ile yerel `local_e5`) çalıştırıldı. Tüm önerilerde bileşen kullanılabilirlik ağırlıkları ve göreli puan formülü doğrulandı; indirme arşivleri 17/17 satırda bire bir doğrulandı.

| Aday | 17-E (Test kodlayıcı) | 17-F (Test kodlayıcı) | 17-F (Yerel E5) |
| --- | --- | --- | --- |
| Backend EN (2 yıl) | Değerlendirilebilir beceri: 7, genel deneyim: 2, 1. `jobicy:8` (0,953704) | Değerlendirilebilir beceri: 14, genel deneyim: 10, 1. `jobicy:7` (0,944444) | Değerlendirilebilir beceri: 14, genel deneyim: 10, 1. `jobicy:1` (0,935897) |
| ML Engineer EN (deneyim yok) | Değerlendirilebilir beceri: 7, 1. `jobicy:2` (1,000000, ağ. 0,55) | Değerlendirilebilir beceri: 14, 1. `jobicy:2` (1,000000, ağ. 0,90) | Değerlendirilebilir beceri: 14, 1. `jobicy:2` (1,000000, ağ. 0,90) |
| Data Analyst TR (3 yıl) | Değerlendirilebilir beceri: 7, genel deneyim: 2, 1. `jobicy:10` (1,000000) | Değerlendirilebilir beceri: 14, genel deneyim: 10, 1. `jobicy:15` (0,924242) | Değerlendirilebilir beceri: 14, genel deneyim: 10, 1. `jobicy:15` (0,924242) |
| Mobile Developer TR (0 yıl) | Değerlendirilebilir beceri: 7, genel deneyim: 2, 1. `jobicy:6` (0,924242, ağ. 0,55) | Değerlendirilebilir beceri: 14, genel deneyim: 10, 1. `jobicy:6` (0,958333, ağ. 1,00) | Değerlendirilebilir beceri: 14, genel deneyim: 10, 1. `jobicy:6` (0,937179, ağ. 1,00) |

Öne çıkan kanıt değişiklikleri:

- `jobicy:1` (Backend EN): 17-E’de tüm beceriler sınıflandırılmamışken (`skills=None`, ağırlık 0,65), 17-F `Python`, `SQL` zorunlu ve `Docker` tercih edilen becerilerini çıkardı (`skills=1,0`, `experience=0,666667`, ağırlık 1,0).
- `jobicy:7` (`en-bench`): 17-E “preferred but not required” deneyimini yanlışlıkla zorunlu `2.0` yıl sayıyordu; 17-F bunu tercih edilen deneyime ayırdı (`minimum_years=None`).
- `jobicy:8` (`en-shift`): 17-E iç içe parantezli ifadeyi yanlış zorunlu gruplara bölüyordu; 17-F belirsiz bıraktı (`skills=None`).
- `jobicy:10` ve `jobicy:15` (Data Analyst TR): `jobicy:10`’da yalnızca `Docker` tercih edilen beceri çıkınca `skills=0,0` aldı ve tam ağırlıkla 0,650000’a düştü; yalnızca bilgi getirme/rol ile kalan `jobicy:15` (ağ. 0,55) 0,924242 ile 1. sıraya geçti. Bu etki RW06 (kanıt duyarlı sıralama politikası) görevinin neden ayrı tutulduğunu doğrular.
- Beceri açığı servisi: Backend adayında değerlendirilebilir ilan paydası 7’den 14’e çıktı; `Python / Java`, `Python / R` ve `Docker / Kubernetes` alternatif grupları yalnızca bir kez sayıldı.
- Yerel E5 kimlikleri: TF-IDF `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`, E5 revizyonu `614241f622f53c4eeff9890bdc4f31cfecc418b3`, anlamsal kimlik `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953`, senkronizasyon girişimi 0.

## Performans gözlemleri

Aynı 17 sentetik pasajdan türetilen 224 açıklamalık sınırlı iş yükü (karakter uzunluğu en az 90, ortanca 147,0, en çok 199) Python 3.11.9 / Windows ortamında 3 tekrarla ölçüldü:

- 17-E ortanca süresi: 0,2503 saniye (koşular: 0,2274 s, 0,3067 s, 0,2503 s).
- 17-F ortanca süresi: 0,5828 saniye (koşular: 0,4953 s, 0,8470 s, 0,5828 s).

Ek cümle ve deneyim kalıbı taraması nedeniyle sentetik iş yükünde süre yaklaşık 2,3 katına çıkmıştır; bu ölçüm gerçek uzun ilanlardan oluşan önceki canlı 224 ilanlık 12,52 s medyanının yerine geçmez. Yorumlama önbelleği bu görevde bilinçli olarak uygulanmadı ve Task 17-H / RW07 kapsamına bırakıldı.

## Regresyon ve tarihsel bütünlük

| Kontrol | Sonuç | Süre / Not |
| --- | --- | --- |
| Hedefli arka uç / eşleştirme / sağlayıcı testleri | 523 / 523 geçti | 39,68 s, dış ağ olayı 0 |
| Hedefli arayüz ve tanılama dışa aktarma testleri | 74 / 74 geçti | 39,35 s, dış ağ olayı 0 |
| Tam çevrimdışı test toplama | 1.606 test toplandı | 5,27 s (betik 6,78 s), çıkış 0 |
| Tam çevrimdışı regresyon paketi | 1.606 / 1.606 geçti | 118,31 s, 0 hata / 0 atlama / 0 ağ olayı |
| `ruff check .`, `pip check`, `git diff --check` | Çıkış 0 | Eklenen Python yorum belirteci 0 |
| Tarihsel `evaluate_model_quality.py verify-original` | Çıkış 0 | Korunan tarihsel ortam |
| Tarihsel `evaluate_model_quality.py verify --manifest ...15b1.json` | Çıkış 0 | `experimental-1.2.0` doğrulandı |
| Tarihsel `evaluate_exploratory.py verify` | Çıkış 0 | Doğrudan sahip yolu doğrulandı |
| Tarihsel bağımsız geri yükleme `verify_restored.py` | Çıkış 0 | Taşınmış girdi denetimi doğrulandı |

## RW05 kararı ve kalan sınırlar

RW05 doğrulanmış iki dilli başlık, zorunluluk/tercih ayrımı, alternatif grup, genel/teknolojiye özgü deneyim, açık sıfır ve olumsuz sayısal ifade kusurları için kapatılabilir; ancak gerçek ilan havuzu üzerinde son kabul karşılaştırması henüz yapılmadığından canlı ilan gereksinim çıkarımı tamamen çözülmüş sayılmaz. Karmaşık iç içe mantıksal ifadeler, genel nitelik başlıkları altındaki niteleyicisiz listeler, serbest gövde metnindeki başlık dışı örtük ifadeler ve aynı teknolojiye bağlı çelişkili yan cümleler muhafazakâr biçimde belirsiz bırakılmaya devam eder. RW06 (kanıt duyarlı sıralama politikası) ve RW07 (yorumlama önbelleği) ayrı görevlerdir.

