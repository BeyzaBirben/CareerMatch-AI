# Hibrit sıralama değerlendirmesi

24 Kasım 2026 tarihinde Python 3.11.9 üzerinde yerel, önceden eğitilmiş `intfloat/multilingual-e5-small` ve Task 07 TF-IDF ile ölçüldü. Varsayılan hibrit ilk ilgili ilanı bulmada ortak kümede E5 ile aynı MRR'yi aldı. Ayrı geliştirme kümesinde hibritin NDCG@3 değeri E5'ten 0,003693 yüksek, MRR değeri 0,031250 düşük çıktı.

## Veri ve deney düzeni

- TF-IDF yalnızca onaylı 24 sentetik eğitim belgesinde bir kez fit edildi. Ortak 10 aday, 28 aday–ilan çifti, özgün aday ve ilan metinleri, ilan kimlikleri ve dereceleri korundu. Bu kümede açık beceri şartı, aday/ilan deneyim çifti ve açık rol tercihi yoktu. Eksik alanlara sonradan bilgi eklenmedi.
- Yeni geliştirme kümesi 24 sentetik aday ve 240 yargıdan oluşur. Aynı 10 görev için İngilizce ve Türkçe ilanlar hazırlandı. Her aday ilgili dildeki 10 ilanı görür. Dört dil çiftinin her birinde altı aday vardır. İlanların tekrar kullanılması varyantları karşılaştırmayı kolaylaştırır ve bağımsız örnek sayısını sınırlar.
- Her adayın iş örneği, hedefi, ilan görevi ve aktarılabilir deneyimi üzerinden 0–3 uygunluk dereceleri ve kısa bir gerekçe **ilk model çalıştırmasından önce** yazıldı. Sıfır ilgisiz, 1 sınırlı, 2 kısmi, 3 doğrudan uygunluğu belirtir. İki aday için on ilanın tamamı ilgisizdir. Dereceler programın skor formülünden üretilmedi. Aynı geliştirici etiketleri ve kuralları hazırladı.
- Aynı aday–ilan havuzu ve etiketler her yönteme uygulanır. P@K paydası K, ikili ilgi sınırı derece > 0, MRR ilk ilgili ilanın tam sıralamadaki ters sırasıdır. NDCG kazancı 2^derece−1, indirgeme log2(sıra+1) ile hesaplanır. Makro ortalama aday bazındadır. İlgili ilanı bulunmayan vakaların ölçütleri sıfırdır. Beşinci sıra ölçütleri yalnızca en az beş ilanlı havuzlarda hesaplandı.
- Her iki deneyde dışlanan ve geçersiz vaka sayısı sıfırdı. E5 CPU üzerinde, ağırlıklar yerelden yüklenerek ve ağ bağlantıları engellenerek çalıştı. Sahte arka uç yalnızca yazılım testlerinde kullanıldı.

| Girdi | Bu çalıştırmadaki dosya SHA-256 |
|---|---|
| Task 07 eğitim | `e4c6cb71a8499c87217948ff509d57bff306e6c090ff4357e6b34add7f3182c9` |
| Task 07 ortak değerlendirme | `7b6b117f2b5bd1107f8fa69c144b49282d2596afccc87ffbc4df0eb9782f34a6` |
| Task 09 geliştirme | `5ca51de7254303345b2ded7050d2a46235046aa52240aa3af9453a3acb145d28` |

Eski iki dosyanın Windows çalışma kopyası CRLF, yeni geliştirme dosyası LF içeriyordu. Doğrulama Git'in LF/CRLF dönüşümünü kabul eder, içerik değişikliğini reddeder ve rapora okunan dosyanın gerçek bayt özetini yazar. E5 revizyonu `614241f622f53c4eeff9890bdc4f31cfecc418b3`, semantik model kimliği `7988d48c9846bce718a23f74d32272f558bc302fc701d2fab8e0d6b83e5244a5`, TF-IDF kimliği `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`. Taksonomi ve rol kataloğu 1.0.0'dır.

## Ortak kıyas

| Yöntem | P@1 | P@3 | R@3 | MRR | NDCG@3 |
|---|---:|---:|---:|---:|---:|
| A · TF-IDF | 0.600000 | 0.533333 | 0.900000 | 0.733333 | 0.777522 |
| B · E5 | 0.800000 | 0.533333 | 0.900000 | 0.850000 | 0.863093 |
| C · RRF | 0.800000 | 0.533333 | 0.900000 | 0.850000 | 0.861377 |
| F · Tam hibrit | 0.800000 | 0.533333 | 0.900000 | 0.850000 | 0.861377 |

Hibrit eksi TF-IDF farkı MRR'de +0,116667, NDCG@3'te +0,083856 oldu. Hibrit eksi E5 farkı MRR'de 0, NDCG@3'te −0,001716 oldu. P@3 ve R@3 üç yöntemde de aynıydı. Kısa havuzlar bu iki ölçütün ayırt ediciliğini sınırlar. Yapılandırılmış üç bileşen 28 çiftin tamamında boş kaldığından hibrit burada yalnızca RRF'yi ölçer.

## Ablasyon ve duyarlılık

Tüm varyantlar değerlendirmeden önce tanımlandı. C yalnızca RRF kullanır. D için 0,50 ve 0,35, E için 0,50, 0,35 ve 0,10 kendi toplamlarına bölünür. F varsayılan 0,50 / 0,35 / 0,10 / 0,05 ağırlıklarını kullanır. İki ek dizi sırasıyla 0,65 / 0,25 / 0,05 / 0,05 ve 0,35 / 0,50 / 0,10 / 0,05'tir. Nötr tamamlama varyantı F ağırlıklarıyla eksik alanlara 0,5 uygular. Her adayın özgün model skorları bir kez hesaplandı. Bileşen ekleme ve çıkarma deneylerinde diğer model ayarları korundu.

| Yöntem | P@1 | P@3 | R@3 | R@5 | MRR | NDCG@3 | NDCG@5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · TF-IDF | 0.666667 | 0.416667 | 0.687500 | 0.784722 | 0.743750 | 0.643155 | 0.689274 |
| B · E5 | 0.916667 | 0.458333 | 0.791667 | 0.847222 | 0.916667 | 0.820935 | 0.832635 |
| C · RRF | 0.833333 | 0.472222 | 0.812500 | 0.868056 | 0.868056 | 0.813498 | 0.823455 |
| D · RRF ve beceri | 0.833333 | 0.472222 | 0.812500 | 0.881944 | 0.868056 | 0.809710 | 0.824974 |
| E · RRF, beceri ve deneyim | 0.833333 | 0.458333 | 0.791667 | 0.902778 | 0.864583 | 0.803973 | 0.837497 |
| F · Tam hibrit | 0.875000 | 0.458333 | 0.791667 | 0.902778 | 0.885417 | 0.824628 | 0.859382 |
| Nötr tamamlama | 0.833333 | 0.472222 | 0.812500 | 0.881944 | 0.868056 | 0.826187 | 0.852882 |
| Metin ağırlıklı | 0.875000 | 0.472222 | 0.812500 | 0.902778 | 0.888889 | 0.849893 | 0.870436 |
| Beceri ağırlıklı | 0.875000 | 0.472222 | 0.812500 | 0.881944 | 0.895833 | 0.831153 | 0.859356 |

- C'den D'ye becerileri eklemek R@5'i 0,8681'den 0,8819'a çıkardı. NDCG@3 ise 0,8135'ten 0,8097'ye düştü. Örneğin bir mobil becerinin dışlanması doğru web rolünü öne aldı, ancak bankacılık örneğinde önemli görev deneyimi yapılandırılmış bir beceri boşluğunun gerisinde kaldı.
- D'den E'ye deneyimi eklemek R@5'i 0,9028'e çıkardı ve NDCG@3'ü 0,8040'a düşürdü. Rol tercihi eklendiğinde NDCG@3 0,8246'ya ve MRR 0,8854'e çıktı. Bu farklar aynı küçük havuzun sıralama değişimleridir.
- 240 çiftte eksik bileşen adetleri metin için 0, beceri için 72, deneyim için 132, rol için 96 oldu. Nötr tamamlama NDCG@3'ü 0,001559 yükseltti, MRR'yi 0,017361 düşürdü. Politika seçiminin etkisi vaka ve ölçüte göre değişti.
- Metin ağırlıklı ayar en yüksek geliştirme NDCG@3'ünü verdi. Aday ayarlar Task 15'te farklı yargılarla denenebilir. Varsayılanlar korundu. Güven aralığı veya anlamlı üstünlük iddiası yoktur.

## Dil çiftleri

Her hücre MRR / NDCG@3 değerlerini gösterir. İlk dil adaya, ikinci dil ilan havuzuna aittir. Bütün ölçütler ve varyantlar yerel JSON raporlarında bulunur.

| Küme | Dil çifti | Aday | TF-IDF | E5 | Hibrit |
|---|---|---:|---:|---:|---:|
| shared | en_en | 6 | 0.7500 / 0.7718 | 0.8333 / 0.8333 | 0.8333 / 0.8333 |
| shared | en_tr | 1 | 0.3333 / 0.5000 | 0.5000 / 0.6309 | 0.5000 / 0.6309 |
| shared | tr_en | 1 | 1.0000 / 1.0000 | 1.0000 / 1.0000 | 1.0000 / 1.0000 |
| shared | tr_tr | 2 | 0.7500 / 0.8221 | 1.0000 / 1.0000 | 1.0000 / 0.9914 |
| development | en_en | 6 | 0.8333 / 0.6486 | 0.8333 / 0.7718 | 0.8333 / 0.7918 |
| development | en_tr | 6 | 0.7389 / 0.6687 | 1.0000 / 0.8334 | 1.0000 / 0.9520 |
| development | tr_en | 6 | 0.7917 / 0.6567 | 1.0000 / 0.9018 | 1.0000 / 0.9018 |
| development | tr_tr | 6 | 0.6111 / 0.5985 | 0.8333 / 0.7768 | 0.7083 / 0.6529 |

Ortak kümede her çapraz dil yönünde yalnızca bir vaka vardır. Geliştirme kümesinde TR→TR grubunda hibrit NDCG@3 düştü. EN→TR grubunda yükseldi. Altı vakalık gruplar dil yeterliliği hakkında genel sonuç vermek için yetersizdir.

## Ortak kümede vaka incelemesi

İlan kodları fikstürdeki özgün kimliklerdir. Derece sütunu beklenen uygunluk sırasını ve eşit dereceleri gösterir.

| Vaka | Yargılar | TF-IDF | E5 | RRF | Tam hibrit |
|---|---|---|---|---|---|
| turkish_backend | strong=3, partial=1, unrelated=0 | unrelated → strong → partial | strong → partial → unrelated | strong → unrelated → partial | strong → unrelated → partial |
| cross_language_no_shared | z_relevant=3, a_distractor=0, b_unrelated=0 | a_distractor → b_unrelated → z_relevant | a_distractor → z_relevant → b_unrelated | a_distractor → z_relevant → b_unrelated | a_distractor → z_relevant → b_unrelated |
| missing_description | strong=2, unrelated=0 | strong → unrelated | strong → unrelated | strong → unrelated | strong → unrelated |
| unseen_terms | z_relevant=3, a_unrelated=0 | a_unrelated → z_relevant | z_relevant → a_unrelated | z_relevant → a_unrelated | z_relevant → a_unrelated |
| zero_overlap | first=0, second=0 | first → second | second → first | second → first | second → first |
| multiple_relevant | devops=3, cloud=3, systems=1, unrelated=0 | devops → cloud → systems → unrelated | devops → cloud → systems → unrelated | devops → cloud → systems → unrelated | devops → cloud → systems → unrelated |

Bu satırlarda değerlendirilebilir beceri şartı ve eşleşmesi yoktur. Deneyim ve rol puanları boştur. Hepsinde `HYBRID_RANKING`, `EXPERIENCE_UNKNOWN`, `ROLE_UNKNOWN` ve `LOW_INFORMATION_COVERAGE` kodları bulunur. Son sütun ilave kodları gösterir.

| Vaka | İlan | TF-IDF | Ham E5 | RRF | Hibrit | Kapsam | İlave kod |
|---|---|---:|---:|---:|---:|---:|---|
| turkish_backend | strong | 0.3501 | 0.9313 | 0.9667 | 0.9667 | 0.5000 | — |
| turkish_backend | unrelated | 0.4374 | 0.8195 | 0.9077 | 0.9077 | 0.5000 | — |
| turkish_backend | partial | 0.2517 | 0.8463 | 0.8885 | 0.8885 | 0.5000 | — |
| cross_language_no_shared | a_distractor | 0.3380 | 0.8379 | 1.0000 | 1.0000 | 0.5000 | — |
| cross_language_no_shared | z_relevant | 0.0000 | 0.8102 | 0.5500 | 0.5500 | 0.5000 | NO_LEXICAL_OVERLAP |
| cross_language_no_shared | b_unrelated | 0.0000 | 0.7820 | 0.5077 | 0.5077 | 0.5000 | NO_LEXICAL_OVERLAP |
| missing_description | strong | 0.3618 | 0.8647 | 1.0000 | 1.0000 | 0.5000 | TITLE_ONLY_JOB |
| missing_description | unrelated | 0.0000 | 0.7940 | 0.5500 | 0.5500 | 0.5000 | NO_LEXICAL_OVERLAP |
| unseen_terms | z_relevant | 0.0000 | 0.9309 | 1.0000 | 1.0000 | 0.5000 | LEXICAL_CHANNEL_UNINFORMATIVE, NO_LEXICAL_OVERLAP |
| unseen_terms | a_unrelated | 0.0000 | 0.7759 | 0.9167 | 0.9167 | 0.5000 | LEXICAL_CHANNEL_UNINFORMATIVE, NO_LEXICAL_OVERLAP |
| zero_overlap | second | 0.0000 | 0.7784 | 1.0000 | 1.0000 | 0.5000 | LEXICAL_CHANNEL_UNINFORMATIVE, NO_LEXICAL_OVERLAP |
| zero_overlap | first | 0.0000 | 0.7751 | 0.9167 | 0.9167 | 0.5000 | LEXICAL_CHANNEL_UNINFORMATIVE, NO_LEXICAL_OVERLAP |
| multiple_relevant | devops | 0.7104 | 0.9193 | 1.0000 | 1.0000 | 0.5000 | — |
| multiple_relevant | cloud | 0.5839 | 0.9178 | 0.9167 | 0.9167 | 0.5000 | — |
| multiple_relevant | systems | 0.2068 | 0.8621 | 0.8462 | 0.8462 | 0.5000 | — |
| multiple_relevant | unrelated | 0.0000 | 0.8310 | 0.4714 | 0.4714 | 0.5000 | NO_LEXICAL_OVERLAP |

Türkçe backend örneğinde hibrit doğru ilanı ilk sırada tuttu. TF-IDF'nin ilgisiz ilana en yüksek puanı vermesi kısmen ilgili ilanı E5'e göre bir basamak düşürdü. Ortak kelimesiz çapraz dil vakasında doğru ilan ikinci sırada kaldı. Dağıtık sistem sözcüklerini içeren yanıltıcı ilan her iki kanalda da öndeydi. Görülmemiş terimlerde sıfır TF-IDF kanalı elenince gerçek E5 sırası korundu. İlgili ilanı bulunmayan `zero_overlap` vakasında en iyi göreli puan 1,0 oldu.

## Yeni kümede gözlenen hatalar ve kazanımlar

| Vaka | Gözlem |
|---|---|
| `false_mobile` | RRF mobil ilanı 0,95, web ilanını 0,60 puanladı. Kullanıcı React Native tespitini dışladı. Web için Angular onayı, deneyim ve rol eşleşmesiyle nihai skor 0,7300, mobil için 0,5278 oldu. İlgili web ilanı birinciye çıktı. |
| `data_java` | E5 ve RRF bankacılık ilanını birinci yaptı. Veri hattı ilanındaki Python veya Java koşulu kullanıcının Java onayıyla karşılandı. Veri hattı 0,8775, bankacılık 0,7750 aldı. Yargılar sırasıyla 3 ve 1 idi. |
| `java_web` | E5 tarayıcı rolünü ilk sıraya aldı. Hibritte ilgisiz JVM ilanı 0,4857 ile 0,4500 alan web rolünün önüne geçti. JVM için Java olumsuz kanıt, web için belirtilen iki çatı da gözlenmedi. İki ilanın beceri puanı sıfırdı. Web rolünün deneyim ve rol uyumu sözcüksel farkı kapatamadı. |
| `architect` | Kullanıcı Spring Boot ve SQL bildirdi. JVM rolünün beceri puanı 0,50, raporlama rolünün 0,80 oldu. Hibrit raporlamayı 0,8383 ile bankacılığın 0,8250 skorunun önüne geçirdi. Yargılar ise 2 ve 3 idi. İlişkili bir beceriyi otomatik olarak Java yeterliliği saymadan görev deneyimini değerlendirmek açık bir sorun. |
| `service_ops` | Başlıkla sınırlı Python ilanı 0,55 kapsamla 0,9242 aldı. Derecesi 3 olan API ilanı tam kapsamla 0,9050 aldı. Nötr tamamlama API ilanını ilk sıraya taşıdı. |
| `ceramics` | On ilanın hepsinin derecesi sıfırdı. Hibrit başlıkla sınırlı ilana yalnız metin bileşeni üzerinden 1,0 verdi. Bu örnek, havuz içinde ilk sıranın mutlak uygunluk eşiği olarak kullanılamayacağını gösterir. |

## Performans ve gizlilik

Gerçek sentetik Türkçe DOCX belgesi bellekte üretildi. Task 04–06 işleme, Task 07–08 indeksleri, hibrit sıralama ve `RankedJob` dönüşümü çalıştırıldı. Çıktıda sentetik gizlilik işareti ve aday UUID'si bulunmadığı kontrol edildi. Bütün model yükleme ve çıkarım sırasında soket bağlantısı engellendi.

Windows, Intel64 Family 6 Model 154 Stepping 3, CPU, dört Torch iş parçacığı ve 16'lık batch kullanıldı. Python 3.11.9, Torch 2.15.0+cpu, sentence-transformers 5.7.0, transformers 4.57.6, NumPy 2.4.6, SciPy 1.17.1 ve scikit-learn 1.9.1 ile ölçüldü. Model yükleme 5957,16 ms, TF-IDF fit 12,93 ms sürdü. On sentetik ilan şablonu benzersiz ilan kimlikleriyle tekrarlandı. Aynı hazırlanmış indeks üzerinde iki ısınma ve on ölçüm yapıldı. Her tekrarda aday yeniden işlendi, tüm havuz sıralandı ve ilk on sonuç açıklandı.

| Ölçüm (ms) | 100 ilan | 1.000 ilan |
|---|---:|---:|
| TF-IDF indeksini kurma | 8,28 | 74,48 |
| Semantik indeksi kurma | 565,36 | 6977,76 |
| Gereksinim ve başlıkları yorumlama | 7,74 | 6,95 |
| Aday kanıtını hazırlama, medyan / p95 | 2,93 / 4,68 | 2,96 / 4,08 |
| Havuz doğrulama, filtre, iki arama ve RRF | 57,07 / 73,25 | 253,55 / 387,40 |
| Yapılandırılmış eşleştirme | 4,35 / 9,71 | 45,32 / 167,81 |
| Nihai puanlar | 0,86 / 0,95 | 8,95 / 14,83 |
| Son sıralama | 0,35 / 0,55 | 3,73 / 6,51 |
| Açıklama ve sonuç nesneleri | 1,52 / 2,75 | 1,71 / 2,81 |
| **Uçtan uca, medyan / p95** | **67,66 / 90,68** | **326,07 / 453,12** |
| Sürecin tepe belleği (bayt) | 881491968 | 902316032 |

İndeks kurma satırları tek ölçümdür. p95 en yakın üst sıra yöntemiyle on ölçümün en büyüğüdür. Tepe bellek tüm süreç içindir. Kısa şablon içeriklerinin tekrarlanması gereksinim yorumlamasını ucuzlatır. Uzun ve benzersiz gerçek ilanlar için aynı süre beklenemez.

Ayrı bir yerel E5 kontrolünde `payments` adayının aynı mesleki metnine iki farklı sentetik ad eklendi. Yapılandırılmış beceri, deneyim ve rol çıktıları on ilanda da aynı kaldı. Ham semantik kosinüsteki en büyük mutlak fark 0,011601 oldu ve ilan sırası değişti. İletişim bilgisini ayıklamak kişisel ayrıntıların bütün etkisini ortadan kaldırmıyor.

## Yeniden üretim ve sınırlar

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_hybrid.py --output data/processed/hybrid_evaluation/shared_run2.json
.\.venv\Scripts\python.exe scripts/evaluate_hybrid_ablation.py --output data/processed/hybrid_evaluation/development_run2.json
.\.venv\Scripts\python.exe scripts/benchmark_hybrid.py --output data/processed/hybrid_evaluation/benchmark_run2.json
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pip check
git diff --check
```

Her tekrar için yeni bir dosya adı seçilir. Bu rapordaki son çalıştırmaların adları `shared_verified.json`, `development_verified.json` ve `benchmark_verified.json` oldu. Üretilen JSON'lar Git dışında kalır. Her vaka için dereceler, sıralamalar, ham skorlar, bileşenler, etkili ağırlıklar ve neden kodları bulunur. Rapor doğrulaması model ve fikstür uyumunu, sıralama ile ölçüt tutarlılığını denetler. Bu veri, istatistiksel kalibrasyon veya gerçek işe alım sonucu içermez.

915 test geçti. Bunların 119'u Task 09'a eklendi. Aynı 119 test, altı isteğe bağlı model paketinin importu engellendiğinde de geçti. GitHub'ın olağan iş akışı hafif kalır. Elle başlatılan model doğrulaması artık iki hibrit değerlendirmeyi de içerir. Uzak iş akışı bu çalışmada yürütülmedi. Task 15 için ayrı etiketleyicilerle hazırlanmış, önceden dondurulmuş, geliştirme sırasında görülmeyen bir son test kümesi gerekir.

## Task 09 güvenilirlik deneyi

Aynı yerel E5 ve TF-IDF modelleriyle ortak 10 vaka ve ayrı 24 geliştirme vakası tekrar çalıştırıldı. Önceki JSON dosyaları ve yargılar korundu. Önceki ve yeni varsayılan raporlarda ilan sıraları, ham bileşenler ve nihai puanlar karşılaştırıldı. Her iki kümedeki 268 aday–ilan çiftinin tümü aynı sonucu verdi. Yeni rapor sürümü v2, kanıt değerlendirmesini ve özgün ağırlıkları da kaydeder. Doğrulayıcı tarihsel v1 raporlarını okuyabilir.

| Küme ve politika | P@3 | R@3 | MRR | NDCG@3 |
|---|---:|---:|---:|---:|
| Ortak, önceki varsayılan | 0,533333 | 0,900000 | 0,850000 | 0,861377 |
| Ortak, yeni varsayılan | 0,533333 | 0,900000 | 0,850000 | 0,861377 |
| Ortak, observed_weight | 0,533333 | 0,900000 | 0,850000 | 0,861377 |
| Geliştirme, önceki varsayılan | 0,458333 | 0,791667 | 0,885417 | 0,824628 |
| Geliştirme, yeni varsayılan | 0,458333 | 0,791667 | 0,885417 | 0,824628 |
| Geliştirme, neutral_half | 0,472222 | 0,812500 | 0,868056 | 0,826187 |
| Geliştirme, observed_weight | 0,402778 | 0,715278 | 0,847222 | 0,779045 |

Nötr tamamlama için özgün ablasyon tablosunun kaynağı `development_verified.json`, güvenilirlik tablosunun kaynağı `reliability_development.json` dosyasıdır. İki raporda 24 vakanın tam sıraları ve yargıları aynıdır. İlk üç sıradaki toplam 72 sonuçtan 34’ü ilgilidir (P@3 = 34/72). Vaka başına geri çağırma değerlerinin ortalaması 13/16’dır. Daha erken alınan `development_ablation.json` raporundaki 0,458333 ve 0,770833 değerleri, Türkçe ilandaki React veya Angular gereksiniminin belirsiz yorumlandığı çalıştırmaya aittir. Alternatif grup düzeltmesi `switch_web`, `false_mobile` ve `platform` vakalarının nötr tamamlama sırasını değiştirmiştir.

- **ceramics ve zero_overlap.** Yargılarında ilgili ilan olmayan bu iki havuzda ilk sıranın varsayılan puanı 1,0, kapsamı 0,50 oldu. Deneysel puan 0,50 oldu. İki politika da aynı ilanı ilk sıraya aldı. Sonuçların kanıt durumu yalnız metinle sıralama ve değerlendirilemeyen gereksinimlerdir. Çalışma zamanında yargılar kullanılmaz.
- **service_ops.** Başlıkla sınırlı ilan metin ve rol tercihiyle varsayılanda birinci oldu (0,9242, kapsam 0,55). Deneysel politikada dördüncüye indi (0,5083). Zorunlu beceri ve deneyim kanıtı içeren tam açıklamalı API ilanı her iki politikada 0,9050 aldı ve deneysel sıralamada ikinciden birinciye yükseldi.
- **builder.** Katalog dışı AuroraIR uzmanlığının ilgili derleyici ilanı her iki politikada birinci kaldı. Kısmi ilan açıklaması ve bilinmeyen teknoloji kayıtta korundu. Teknik gereksinimin değerlendirilememesi olumsuz bir uygunluk kararı üretmedi.
- **Gerilemeler.** Geliştirme kümesinde deneysel politika NDCG@3 bakımından 3 vakada iyileşti, 7 vakada geriledi, 14 vakada eşit kaldı. Gerileyen vakalar payments, web_access, warehouse, research, junior, ux_code ve intern idi. Junior vakasında NDCG@3 0,9639'dan 0,1738'e düştü. Eksik bileşenlerin katkısını sıfırda bırakmak daha az ayrıntı veren ilgili ilanları da geriye itebiliyor.

Varsayılan politika korunmuştur. Küçük ve aynı geliştirici tarafından etiketlenmiş deney kümesi mutlak uygunluk kalibrasyonu için yeterli değildir. Tarihsel TR→TR karşılaştırmasında hibrit NDCG@3 0,6529, E5 ise 0,7768 aldı. Sentetik isim değişiminin semantik skora ve sıralamaya etkisi sürmektedir. Daha geniş adalet değerlendirmesi, bağımsız test ve nihai politika seçimi Task 15 için açıktır.

Gerçek çalıştırma dosyaları Git dışındaki `data/processed/hybrid_evaluation/reliability_shared.json` ve `reliability_development.json` raporlarıdır. Her iki deney de `scripts/evaluate_hybrid_ablation.py --suite shared` veya `--suite development` ve ayrı bir `--output` yolu ile tekrarlanabilir.

Güvenilirlik güncellemesinin tam test koşusunda önceki 915 test ve 20 yeni regresyon testi birlikte geçti (935 test, 79,27 saniye). Ruff, bağımlılık ve Git farkı denetimleri başarılıydı. Task 09 kapsamındaki 21 Python dosyasında yorum belirteci sayısı sıfırdı.

## Task 15 follow-up

The historical fixtures above remain the reproduction reference. The [Task 15 evaluation](FINAL_MODEL_EVALUATION.md) reports the new synthetic families, their distinct binary threshold, graded NDCG and family-level uncertainty.
