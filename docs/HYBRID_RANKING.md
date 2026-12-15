# Hibrit ilan sıralaması

Task 09, adayın seçtiği tercihler ve mevcut CV kanıtıyla aynı aramadaki ilanları sıralar. Her sonuçta hem kullanılan bileşenler hem de değerlendirilemeyen alanlar görülebilir. Puan iş bulma olasılığı, işe alım kararı veya doğrulanmış yetkinlik yüzdesi olarak yorumlanamaz.

## Güncel üretim rol kanıtı

17-E üretimdeki rol karşılaştırmasına, katalogla doğrulanmış başlık yorumunu iletir. Rol bileşeni mevcut `match_role` ile hesaplandığı için tanınan yeni roller kullanılabilir ağırlığı, etkin ağırlıkları ve sıralamayı değiştirebilir. Kıdem filtresi servis havuzuna uygulanır. Kıdemden sayısal deneyim veya ek puan üretilmez. Aşağıdaki tarihsel Task 09 sonuçları önceki yorumlayıcıyla elde edildi. [Sentetik karşılaştırma](REAL_WORLD_ROLE_SENIORITY_VALIDATION.md)

## Kullanım

Python 3.11 ve Task 07–08 bağımlılıklarıyla, onaylı E5 kurulumu yerelde hazır olduğunda aşağıdaki örnek çalışır. Örnekteki eğitim belgeleri ve ilanlar sentetiktir.

```python
from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker, HybridRankingConfig
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.planning import SearchPreferences
from careermatch.schemas import CandidateProfile

corpus, cases, _ = load_evaluation_fixtures()
baseline = TfidfBaseline().fit(corpus)
encoder = SemanticEncoder()
ranker = HybridRanker(baseline, encoder, HybridRankingConfig(language="tr"))
index = ranker.build_index(cases[0].canonical_jobs())
candidate = CandidateProfile(
    source_file_type="docx",
    clean_text="Python ve FastAPI ile ödeme servisleri geliştirdim.",
    confirmed_skills=["Python"],
)
preferences = SearchPreferences(selected_roles=["Backend Geliştirici"])
results = ranker.rank(candidate, index, preferences=preferences, top_k=3)
for result in results:
    if result.final_score is not None:
        ranked_job = result.to_ranked_job()
        print(ranked_job.rank, ranked_job.job.title, ranked_job.explanation)
```

Task 04 çıktısı doğrudan kullanılabilir. Task 05 ile zenginleştirilmiş profilde geçerli pozitif beceri konumları varsa bunlar yeniden kullanılır. Task 06'daki `SearchPreferences` veya aynı aday ve katalog sürümleri için oluşturulmuş `CandidateSearchProfile` kabul edilir. Önerilen roller arasından kullanıcı tarafından onaylanan seçimler korunur.

## Hesaplama sırası

1. `build_index` mevcut sparse TF-IDF ve dense E5 indekslerini hazırlar. E5'in iş ilanı önbelleği, Türkçe ve İngilizce önekleri, parçalama ve yerel model bütünlük denetimi Task 08'den gelir. Model revizyonu `614241f622f53c4eeff9890bdc4f31cfecc418b3`. Aynı indeks sonraki adaylar için kullanılabilir. Eşdeğer gereksinim alanları indeks oluşturulurken bir kez yorumlanır.
2. `rank` adayın normalleştirilmiş özgün metnini her yöntem için bir kez işler. Task 07 ve 08'in ilan temsili başlık ve açıklamadır. Kullanıcı onayları, deneyim ve roller ayrı değerlendirilir. İki indeksin modelleri, içerikleri ve sabit ilan kimlikleri denetlenir.
3. Şehir, ülke, çalışma modu, istihdam türü, sağlayıcı ve ilan yaşı filtreleri uygun havuzu belirler. Uzaktan çalışma isteğinde belirsiz mod elenir. Gerekli konum veya yayın tarihi eksikse ilan o filtreden geçemez. Konum eşleşmesi harf büyüklüğünden bağımsız tam alan eşleşmesidir. Tarih filtresini yeniden üretmek için saat dilimli `as_of` verilebilir. Rol tercihi ayrı bir puandır. Anahtar kelimeler ve kıdem alanı arama planına aittir.
4. Her iki yöntemin tam sonuçları kimlikle birleştirilir. Filtrelenmiş havuzun tümü puanlandıktan sonra sonuçlar azalan nihai puana ve eşitlikte ilan kimliğine göre sıralanır. Puanlanamayan sonuçlar sonda, kendi aralarında kimlik sırasındadır. Top-K ve açık sonuç limiti son aşamada uygulanır.

## Ağırlıklı karşılıklı sıra birleştirmesi

Varsayılanlar `hybrid_rrf_v1` sürümünde sabittir. Sözcüksel ağırlık 0,40, semantik ağırlık 0,60 ve yumuşatma sabiti 10'dur. Kullanılabilen kanalların ağırlıkları toplamları 1 olacak biçimde yeniden dağıtılır.

```text
retrieval = (k + 1) × [wL / (k + rankL) + wS / (k + rankS)]
```

En yüksek teorik ağırlıklı RRF değeri 1/(k+1) olduğundan sonuç 0–1 aralığındadır. Ham TF-IDF ve E5 kosinüsleri, E5'in (cos+1)/2 dönüşümü ve her yöntemin özgün sırası tanıda korunur. Formüldeki sıralar filtrelenmiş havuzda hesaplanır. Tam eşit skorlarda kaplanan konumların aritmetik ortalaması alınır. Örneğin ikinci ve üçüncü sırayı paylaşan iki ilan da 2,5 alır.

Sıfır TF-IDF aday vektörü veya havuzda tek farklı skor değeri o kanalı bilgilendirmeyen kanal yapar. Bilgilendirici bir sözcüksel kanalda tek bir ilanın örtüşmesi sıfırsa onun sözcüksel katkısı sıfırdır. Bu ilan için ağırlık semantik kanala aktarılmaz. İki kanal da ayırt edemediğinde metin bileşeni `None` olur. Tek ilanlık havuz da bu kurala tabidir. Model bulunamazsa veya vektör doğrulaması başarısız olursa işlem hata verir. Havuzdaki ilanları değiştirmek aynı ilanın puanını değiştirebilir.

## İlan gereksinimleri ve beceri kanıtı

`RequirementInterpreter` Task 05'in 101 becerili kataloğunu ve eş adlarını kullanır. Yapılandırılmış zorunlu ve tercih edilen alanlar kendi kategorilerinde önceliklidir. Çelişkiler uyarı üretir. Bilinen eş adlar tek ada indirgenir. Kanıt konumları normalleştirilmiş `CanonicalJob.description` üzerinde başlangıç dahil, bitiş hariç konumlardır. Yapılandırılmış alanlara konum eklenmez.

Açık EN/TR başlıkları, zorunluluk cümleleri, olumsuzluk ve bitişik alternatifler tanınır. “Our company uses Kubernetes, but this role requires Python and FastAPI” cümlesinde Kubernetes genel kullanımdır. “No prior Docker experience required” zorunlu beceri üretmez. “Zorunlu Beceriler: React veya Angular” tek bir gereksinim birimidir. Açık başlık altındaki yalnızca teknoloji adları ve bağlaçlardan oluşan listelerde iş bağlamı, tek başına belirsiz olan teknoloji adlarını ayırt etmekte kullanılır. Bilinmeyen yapılandırılmış adlar ve açık listelerdeki tanınmayan etiketler ayrı tutulur. Serbest metindeki her yeni teknolojiyi keşfetme garantisi yoktur.

| Aday kanıtı | Varsayılan kredi |
|---|---:|
| Kullanıcı tarafından onaylanan beceri | 1,00 |
| Kullanıcının kabul ettiği otomatik tespit | 1,00 |
| Olumlu otomatik tespit | 0,75 |
| Öğrenilen, olumsuzlanan, çelişkili, belirsiz, hariç tutulan veya gözlenmeyen | 0,00 |

Kullanıcı dışlaması önce gelir. Sonra manuel onay, kabul edilen tespit ve otomatik durum uygulanır. Aynı becerinin olumlu ve olumsuz geçtiği otomatik çıkarım belirsiz sayılır. Profilin özgün metni ve onayları değiştirilmez. Java, JavaScript, React, React Native, Docker ve Kubernetes gibi farklı beceriler birbirinin yerine geçmez.

Zorunlu veya tercih edilen kategori içinde birim kredilerinin ortalaması alınır. Bir alternatifin kredisi üyelerindeki en yüksek geçerli değerdir. `required_coverage` ve `preferred_coverage` değerleri sonuçta `skills.required` ve `skills.preferred` alanlarındadır. İki kategori biliniyorsa beceri puanı 0,80 × zorunlu + 0,20 × tercih edilendir. Tek kategori varsa kendi ortalaması kullanılır ve `category_coverage` 0,80 veya 0,20 olur. İkisi de bilinmiyorsa beceri puanı boştur.

Sonuç eşleşen zorunlu ve tercih edilen becerileri, profilde kanıtı bulunmayan her iki kategoriyi, öğrenme ve belirsizlik durumlarını, sınıflandırılmamış geçişleri ve karşılanan alternatifleri taşır. Karşılanmayan alternatif tek grup olarak gösterilir. Öğrenme veya belirsizlik, gereksinimin neden pozitif kredi almadığını da açıklayabilir. Düz `RankedJob` listelerinde belirsiz ve öğrenilen beceriler `unknown_skills` içine alınır. Kategoriler çakışmaz.

## Deneyim, rol ve nihai puan

Genel deneyim iki tarafta da biliniyorsa `min(aday_yılı / gereken_yıl, 1)` kullanılır. Bilinen aday süresi ve sıfır yıllık gereksinim 1 verir. Aday süresi bilinmiyorsa sıfır yıllık ilanda da bileşen boş kalır. Teknolojiye özgü süre veya belirsiz/çelişkili deneyim ifadesi genel aday yılıyla karşılanmış sayılmaz. Açık genel asgari süre ifadeleri okunabilir. Aday deneyimi metinden veya tarihlerden tahmin edilmez.

Rol eşleştirmesi Task 06 kataloğundaki Türkçe/İngilizce tam başlığı, eş adları ve açık ilişkileri kullanır. Seçilmiş roller arasında en iyi eşleşme alınır. Tam eşleşme 1, katalog ilişkisi 0,5, tanınan farklı rol 0 alır. Eşleşmeyen başlık veya açık tercihin yokluğu boş bileşen üretir. Bu puan adayın seçimini temsil eder.

| Bileşen | Ağırlık |
|---|---:|
| Birleştirilmiş metin sırası | 0,50 |
| Beceri kanıtı | 0,35 |
| Deneyim | 0,10 |
| Rol | 0,05 |

`available` politikasında nihai puan, mevcut puanların ağırlıklı toplamının mevcut ağırlık toplamına bölümüdür. Bu toplam `quality.available_weight`, kullanılan katsayılar `quality.effective_weights` içindedir. Alanların bilinirliği ayrı bayraklarla taşınır. Başlık veya kısa açıklama için kalite uyarısı verilir. Düşük kapsamı açıklamada göstermek puana gizli bir kesinti eklemez. `neutral_half` duyarlılık seçeneği mevcut ağırlıkları korur ve eksik ağırlıklı bileşenlere 0,5 uygular. Her iki politikada da değerlendirilebilir pozitif ağırlık yoksa sonuç puanlanamaz.

## Açıklama, güvenlik ve sınırlar

Açıklamalar Türkçe veya İngilizce şablonlardan, gerçek bileşen katkılarından ve kanıt türlerinden üretilir. Örneğin kullanıcı Python'u onaylamış ve zorunlu Kubernetes için kanıt yoksa açıklamada “Kullanıcı onayı — Python” ve “Zorunlu, profilde kanıt yok — Kubernetes” yer alır. İngilizce çıktıda tercih edilen Rust eksikse “Preferred, no evidence — Rust” yazılır. Her kategori için en fazla dört ad gösterilir. Ayrıntılar yapılandırılmış sonuçta kalır.

`HybridMatch.to_ranked_job()` özgün ilanı, URL'yi, kaynak durumunu ve sırayı korur. `semantic_score` alanına E5'in normalize edilmiş kosinüsü yazılır. Beceri, deneyim ve rol alanları mevcutsa aktarılır. Nihai puanı boş olan bir kaydı zorunlu sayısal puan isteyen `RankedJob` biçimine dönüştürmek açık hata verir.

İlan metni veri olarak işlenir. İçerik komut çalıştıramaz veya ağırlıkları değiştiremez. Aday vektörleri kalıcı depolamaya yazılmaz. Sonuçlarda aday kimliği, CV metni ve aday vektörü yer almaz. Yapılandırılmış puanlar ad, okul prestiji veya korunan kişisel özellikleri kullanmaz. Serbest metin temsilleri kişisel ayrıntılardan etkilenebilir. Sentetik ad değişikliğinin gerçek sonuçları değerlendirme belgesindedir.

Varsayılan havuz sınırı 1.000, döndürülebilen üst sınır 100 ilandır. Yapılandırılabilir iki üst sınır 5.000'i geçemez. Alt model sınırları da uygulanır. Yapılandırılmış gereksinim alanı başına en fazla 256 değer ve değer başına 256 karakter kabul edilir. Aday–ilan skoru hesaplanır. İlanlar arası benzerlik matrisi kurulmaz. Uzun, iç içe veya örtük gereksinim cümleleri ve katalog dışı unvanlar belirsiz kalabilir.

119 yeni çevrimdışı test birleştirme, tercih kaynağı, kanıt durumu, iki dil, eksik bilgi, alternatifler, veri gizliliği, raporlar ve PDF/DOCX entegrasyonunu kapsar. Tam pakette 915 test geçti. Gerçek E5 ile yapılan deneyler ve yeniden üretim komutları [hibrit değerlendirme raporunda](HYBRID_EVALUATION.md) bulunur.

## Göreli sıra ve gereksinim kanıtı

`HybridMatch.evidence_assessment`, sonucun sıralamaya hangi bilgilerle girdiğini ve hangi gereksinim türlerinin profilde destek bulduğunu ayrı alanlarda sunar. Değerlendirme ilan sırasını, nihai puanın büyüklüğünü, E5 eşiğini veya uygunluk etiketlerini kullanmaz.

| Alan | Yorum |
|---|---|
| `ranking_basis` | Pozitif yapılandırma ağırlığıyla değerlendirilebilen bileşenlere göre `retrieval_only`, `structured_only`, `retrieval_and_structured` veya `unscorable`. Rol tercihi sıralamaya katkıda bulunabilir. |
| `description_quality` | İlanın özgün `missing`, `snippet` veya `full` değeri. Eksik açıklamalı bir ilanın ayrıca yapılandırılmış gereksinimleri olabilir. |
| `evaluated_requirements` | Değerlendirilebilen zorunlu beceri, tercih edilen beceri ve sıfırdan büyük asgari deneyim kategorileri. |
| `positively_supported` | En az bir beceri için geçerli eşleşme bulunan kategoriler ve karşılanan pozitif deneyim alt sınırı. Bir kategorinin listelenmesi o kategorideki bütün şartların karşılandığını göstermez. Ayrıntılar beceri gözlemlerindedir. |
| `requirement_evidence` | En az bir gereksinime destek varsa `positive_observed`, karşılaştırma yapılabilmiş ancak olumlu eşleşme bulunamamışsa `insufficient_positive_evidence`, karşılaştırılabilir şart yoksa `not_assessable`. |
| `absolute_suitability` | Her sonuçta `undetermined`. İlan havuzu içindeki ilk sıra, adayın işe uygunluğunu doğrulamaz. |

`quality.configured_weights` özgün katsayıları, `effective_weights` hesapta kullanılanları, `available_weight` ise ölçülebilen bileşenlerin özgün ağırlık toplamını verir. Örneğin açıkça olumsuzlanan bir zorunlu beceri sıfır puanla değerlendirilebilir. Bu, kapsamı artırabilir ama olumlu eşleşme üretmez. Kullanıcının dışladığı, olumsuzladığı ve hakkında bilgi vermediği becerilerin gözlem türleri ayrı saklanır. Katalog dışı uzmanlığa sahip bir aday metin aramasında görünebilir.

Tek ilanlı veya iki kanalın da eşit skor verdiği havuzda metin bileşeni boştur. Varsa beceri, deneyim ve rol bileşenleri kullanılabilir. Gelecekteki öneri servisi ve arayüz, göreli sıranın yanında ilan açıklamasının durumunu ve gereksinim kanıtını gösterebilir. Düz `RankedJob` dönüşümünde neden kodları ve iki dilli açıklamalar korunur. Canlı kaynaklar eksik açıklama gönderdiğinde bu durum açıkça taşınmalıdır.

Deneysel `observed_weight` seçeneği yalnızca gözlenen bileşenlerin **özgün ağırlıklarıyla** hesaplanan katkılarını toplar. Eksik bileşen ham veride boş kalır ve ağırlığı diğerlerine aktarılmaz. Hiçbir bileşen değerlendirilemiyorsa sonuç yine puanlanamaz. Varsayılan `available` politikası ve ağırlıklar korunmuştur.

## Task 15 experimental profile

The service can explicitly select the enhanced interpreter and candidate retrieval representation. Legacy remains the default. See the [error examples and integration details](MODEL_QUALITY_IMPROVEMENTS.md) and the [development comparison](FINAL_MODEL_EVALUATION.md).

## Güncel gereksinim yorumu

Legacy 17-F yorumu zorunlu ve tercih edilen grupları aday kanıtıyla aynı grup puanı üzerinden karşılaştırır. Açık genel alt sınır önceki deneyim formülüne girer. Tercih, belirsizlik ve teknolojiye özgü süre tek başına genel deneyim puanı oluşturmaz. Kanıt değiştiğinde göreli puan ve sıra değişebilir. [Aynı sentetik havuzdaki karşılaştırma](REAL_WORLD_REQUIREMENT_EXTRACTION_VALIDATION.md)

## Kanıt duyarlı sıralama politikaları

Görev 17-G, mevcut `legacy` göreli hibrit puanını (`0.50 / 0.35 / 0.10 / 0.05`) değiştirmeden korur ve varsayılan sıralamayı `legacy` olarak sürdürür. `QualificationEvidence` eksik kanıtı olumsuz yeterlilikten ayırır; isteğe bağlı deneysel `evidence_aware`, `coverage_adjusted` ve `evidence_grouped` sıralama politikaları ayrı `ordering_score` ve `legacy_rank` alanlarıyla izlenir. [Kanıt duyarlı sıralama doğrulaması](REAL_WORLD_EVIDENCE_AWARE_RANKING_VALIDATION.md)
