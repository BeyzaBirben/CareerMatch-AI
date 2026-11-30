# Task 15-B · Operasyonel kalite ve bağımsız değerlendirmeye hazırlık

**Karar.** Geliştirme sayıları yeniden üretildi. Bağımsız değerlendirme yürütücüsü, geçerli girdide puanlamadan önce duruyor. İnsan incelemesi için dosyalar hazırlanabilir. Nihai koşu için yürütücü düzeltmesi ve yeni, sürümlenmiş manifest gerekiyor. Üretimde legacy profil kullanılıyor.

## Dondurulmuş deney ve metrikler

| Kayıt | Doğrulanan değer |
|---|---|
| Profil ve ağırlıklar | `experimental-1.1.0`, erişim/beceri/deneyim/rol = 0,40 / 0,40 / 0,15 / 0,05 |
| Manifest SHA-256 | `019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0` |
| Referans Git revizyonu | `a3e87448910efcf03634c87afa06c244710b0b10` |
| Yerel E5 revizyonu | `614241f622f53c4eeff9890bdc4f31cfecc418b3` |
| TF-IDF / eğitim korpusu | `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821` / `a75a89cfed068e307cac311b733351faae07ad7ce559e2b9466286b14c463c4a` |
| Geliştirme sıralama girdisi | `11ab692b8108d6acd3c5600e3d9052ee4219ed1b5cb2986b78962242cfff82b2` |
| Geliştirme çıkarım etiketleri | `8d493d4aa958efb19ad03e2e56d57a896586d823edeb8fe0cbcea9f1d349396d` |

`verify` başarılı. 137 dosya girdisi, kaydedilen çalışma zamanı, tarihsel parmak izleri ve geliştirme raporu özeti eşleşti. Altı ana yöntem aynı eksiksiz 320 yargıyı kullandı. Saklanan sıralamalardan 22 yöntem × 16 aday için ikili P/R/MRR (eşik ≥2) ve dört dereceli NDCG yeniden hesaplandı. Sıralama, aday, dil, çıkarım ve kapsam CSV satırları JSON ile karşılaştırıldı. Yerel gerçek E5 ile eski profilin 16 tam sırası yeniden üretildi. İki çıkarım raporu da kayıtla eşleşti.

Legacy, başlangıç ağırlıklı E ve seçilmiş E için NDCG@5 sırasıyla **0,819350, 0,896004 ve 0,912802**. Kaydedilmiş altı vektörde en yüksek nokta 0,913377. Önceden belirlenmiş 0,005 toleransı içindeki ilk uygun vektör seçilmiş. Kayıtlı sonuçların denetiminde yeni ağırlık araması yapılmadı. Bileşen çıkarma deneylerinin referansı E ve başlangıç ağırlıklarıdır. Eski gereksinimler deneyi beceri ve deneyimi birlikte geri alır. Sentetik ilk on kapsam karşılaştırması başlangıç ağırlıklı D/E, operasyonel karşılaştırma ise D/seçilmiş E kullanır. Dil yönü puanlarında havuz önce ilan diline göre daraltılır ve ideal sıralama o alt havuzdan hesaplanır. Ortalama fark +0,093452 ve aile düzeyinde %95 bootstrap aralığı [0,049747, 0,139939] yeniden elde edildi. Bunlar aynı 16 sentetik geliştirme ailesinin ölçümleridir. İncelenen geliştirme sonuçlarında sayısal tutarsızlık bulunmadı.

## Yerel Jobicy incelemesi

Veritabanı `mode=ro` ve `query_only=ON` ile açıldı. Gösterim, işleme, embedding ve saklama izinleri kontrol edildi. En son 100 saklanan kayıt içinde 100 kayıt saklama süresindeydi, 46 kayıt Türkiye/uzaktan filtrelerine uydu, taze aktif sayısı sıfırdı. Her iki profil için önceki raporun ilk on anonim kimliği ve sırası eşleşti. Önceki çıktı bütün 46 ilanın içerik özetlerini saklamadığı için geçmişle bayt düzeyinde özdeşlik kurulamaz. İki yıllık, altı becerisi onaylı sabit sentetik backend adayı ve yerel gerçek E5 kullanıldı. Canlı istek, ham içerik dışa aktarımı veya aday vektörü kaydı yapılmadı.

| 46 tarihsel ilan | Legacy | Seçilmiş E |
|---|---:|---:|
| Bilinen beceri bulunan açıklama | 43 | 43 |
| Ham beceri ifadesi | 515 | 515 |
| Zorunlu / tercih / sınıflanmamış / belirsiz / gerekmiyor ifadeleri¹ | 6 / 4 / 414 / 90 / 1 | 12 / 6 / 406 / 90 / 1 |
| Tekilleştirilmiş gruplar, aynı sınıf sırasıyla | 4 / 4 / 242 / 63 / 1 | 10 / 6 / 234 / 63 / 1 |
| Toplam grup / birden fazla becerili grup | 314 / 15 | 314 / 15 |
| Değerlendirilebilir gereksinimi olan ilan, deneyim dahil | 7 | 13 |
| Beceri bileşeni hesaplanabilen ilan | 6 | 10 |
| Bu ilanlardan pozitif aday beceri eşleşmesi olmayan | 5 | 9 |
| Aday profilinde beceri kanıtı hiç olmayan karşılaştırma | 0 | 0 |
| Eksik veya kırpılmış açıklama işaretli ilan | 0 | 0 |

¹ İlk satırlar kaynak konumlarındaki ifadeleri, grup satırları yorumlayıcının birleştirdiği kanıtları sayar. Öğrenme sınıfında sıfır gözlendi.

**İşleme yolu.** Saklanan açıklamalar zaten sağlayıcı normalizasyonundan geçmişti. 46 metnin tamamı çok satırlıydı, `full` işaretliydi ve `plain()` tekrar uygulandığında aynı metni verdi. Hiçbir ilanda yapılandırılmış zorunlu/tercih beceri listesi yoktu. Çıkarıcı metindeki becerileri yakaladı. Yorumlayıcı bağlamı sınıflandırdı, alternatifleri grupladı ve aynı grupları tekilleştirdi. `match_skills` yalnızca zorunlu veya tercih gruplarında aday kanıtına puan veriyor. Boş grup kümesi `None`, değerlendirilmiş fakat eşleşmeyen grup **0** üretiyor. Hibrit sıralayıcı mevcut bileşenlerin ağırlıklarını yeniden ölçekliyor. Kanıt değerlendirmesi sıralama dayanağını ve yeterliliğe ilişkin kanıtı ayrı döndürüyor.

### Anonim ilk on

Aşağıdaki iki sıralamanın birleşiminde 11 kimlik var. Çizgi o profilde ilk on dışında demektir. İki profilin ilk onundaki **her satırda** açıklama tam, zorunlu grup 0, tercih grubu 0 ve beceri puanı kullanılamaz. Neden, adayın becerilerinin eksikliği değil, o profilin puanlanabilir grup üretmemesidir. İfade sayısı her tekrarı, parantez içi farklı kanonik becerileri sayar.

| İlan | Legacy sıra / skor | Seçilmiş E sıra / skor | Beceri ifadesi (farklı) | İlk onda kullanılabilen rol / deneyim, D → E | Kanıt, D → E |
|---|---|---|---:|---|---|
| J005 | 1 / 0,87500 | — | 13 (12) | yok / yok → — | M → — |
| J006 | 2 / 0,77863 | 1 / 0,76438 | 6 (4) | yok / 0,667 → yok / 0,667 | Y → Y |
| J045 | 5 / 0,66579 | 2 / 0,75694 | 14 (11) | yok / yok → yok / 1 | M → D |
| J043 | 3 / 0,69667 | 3 / 0,69667 | 11 (7) | yok / yok → yok / yok | M → M |
| J019 | 4 / 0,68095 | 4 / 0,68095 | 16 (8) | yok / yok → yok / yok | M → M |
| J013 | 6 / 0,61402 | 5 / 0,61148 | 20 (11) | 0,5 / yok → 0,5 / yok | D → D |
| J011 | 7 / 0,60619 | 6 / 0,60619 | 12 (8) | yok / yok → yok / yok | M → M |
| J009 | 8 / 0,58824 | 7 / 0,58824 | 22 (9) | yok / yok → yok / yok | M → M |
| J004 | 9 / 0,52000 | 8 / 0,52000 | 8 (6) | yok / yok → yok / yok | M → M |
| J033 | 10 / 0,51483 | 9 / 0,51483 | 2 (2) | yok / yok → yok / yok | M → M |
| J020 | — | 10 / 0,47929 | 20 (9) | — → yok / yok | — → M |

M = yalnız metinsel sıralama, gereksinim değerlendirilemiyor. Y = metin ve yapılandırılmış bileşen var, değerlendirilen gereksinim için pozitif kanıt yetersiz. D = metin ve yapılandırılmış bileşen var, gereksinim kanıtı değerlendirilemiyor. J045'teki 0–7 yıl aralığının sıfır alt sınırı deneyim bileşenine tam puan verirken kanıt değerlendirmesi pozitif asgari yıl arıyor. J013'te rol eşleşmesi sıralamaya katkı veriyor. Bu iki ilanın sınıfı bu yüzden yalnızca metinsel değil.

Legacy'de beceri bileşeni bulunan ilanların sıraları 19, 25, 40, 41, 43, 46. Seçilmiş E'de J005/13, J022/17, J018/31, J037/34, J032/38, J034/39, J007/40, J026/41, J017/45 ve J038/46. Tek pozitif beceri puanı her ikisinde de J022'de 0,333. J005'in metinsel puanı 0,875 kalırken E iki tercih grubu buluyor. Beceri puanı 0, rol 0,5 ve deneyim 0,4 ile birleşince toplam 0,435 oluyor. Bilinmeyenle ölçülen sıfır arasındaki fark böylece ilk onun bileşimini de etkiliyor.

**Neden.** Seçilmiş ilk ondaki on ilanda da teknoloji saptandı. Sekizinde aday niteliğine işaret eden ifade kalıpları, altısında ek/tercih becerilerine benzeyen başlıklar, yedisinde görev başlıkları vardı; kategoriler örtüşüyor. İncelenen örneklerde teknoloji adları aday yeterliliği, sorumluluk, şirketin kullandığı ürün veya öğrenme bağlamında geçiyordu. J043'te aday deneyimini anlatan ifadeler ve görev ifadeleri farklı bölümlerde, J011'de yeterlilik ve alternatif teknoloji anlatımı aynı maddede, J033'te şirket/ürün bağlamında teknoloji adları vardı. 43/46 bilinen beceri ve ilk onda sıfır kullanılabilir beceri bileşeni, asıl kaybı **bağlamdan puanlanabilir gruba geçişte** konumlandırıyor. Eksik taksonomi de gözlendi (Haskell ve OpenTelemetry tanınmadı; Postgres ve Golang tanındı). Üç ilanda bilinen teknoloji saptanmadı. Bunların kaçında gerçekten teknik yeterlilik bulunmadığına dair bağımsız etiket yok. Ham HTML tutulmadığından normalizasyon öncesi kaynakla doğrudan karşılaştırma yapılamadı. Gerçek ilan havuzunda doğruluk ölçülmedi.

## Kalan çıkarım sorunları

Belirsiz sınıfında dört doğru, üç yanlış pozitif tahmin var. Precision 4/7 = **0,5714**. Üç ilave tahmin `req-3` (yan hak içindeki Swift kursu), `req-24` (açık zorunlu Rust deneyimi) ve `req-27` (İngilizce sıradan “go” fiili). Sınıfın dört doğru etiketini de bulmuş olması bu üç hatayı telafi etmiyor.

Aşağıdaki örnekler bu denetimde üretilmiş sentetik sorun örnekleridir. Bağımsız değerlendirmeden hariç tutulmalıdır.

| Örnek | Gözlenen veya beklenen davranış |
|---|---|
| “We go home after lunch.” / “Required skills: Go” | İlkinde belirsiz Go yanlış pozitifi, ikincisinde doğru zorunlu beceri. Sıradan fiilden mesleki kanıt üretilmemeli. |
| “Who you are” altında “Proficiency in Redis” | Sınıflanmamış. Adaydan beklenen açık yeterlilik ile genel başlık ayrı değerlendirilmelidir. |
| “Qualifications: SQL” / “Responsibilities: Maintain Linux nodes.” | İlki belirsiz, ikincisi görev bağlamı. Tek başına teknoloji adı zorunluluk kanıtı vermez. |
| “You need hands-on experience in Redis.” | Açık nitelik ifadesine rağmen sınıflanmamış. |
| “Required qualifications: XylophoraDB” | Bilinmeyen ad korunuyor, puanlanabilir grup oluşmuyor. Kanonik beceri uydurulmamalı. |
| “We require 3 years of Haskell experience.” | Genel deneyim olarak dönüyor. Python ile aynı kalıp teknolojiye özel dönüyor. Haskell'in katalog dışında olması kapsamı genel deneyime çevirmemeli. J006'da aynı sınırlama adayın iki yılını genel eşiğe karşı puanladı. |
| Etiketli adın ardından teknik paragraf / etiketsiz ad / teknik paragraftan sonra e-posta | İlkinde başlık ayıklanıyor. Diğer ikisi deneysel ön işlemede korunuyor. Ölçülen başlık değişmezliği serbest metindeki kişisel verilere genellenemez. |

## Örneklem ve bağımsızlık

16 ayrı aday ailesi, 20 ayrı ilan ailesi, aday dilinde 8/8 ve ilan dilinde 10/10 İngilizce/Türkçe vardı. Frontend ve veri analistliği ikişer adayla temsil edildi. Backend, Java, full-stack, Android, veri bilimci, makine öğrenmesi, veri mühendisliği, DevOps, bulut, QA otomasyonu, veritabanı ve genel yazılım mühendisliği birer adayla temsil edildi. Deneyim dağılımı (yıl → kişi) bilinmiyor → 1, 0 → 1, 1 → 1, 2 → 3, 3 → 3, 4 → 3, 5 → 2, 6 → 1, 7 → 1. Staj ve kariyer geçişinde birer örnek var. Platform mühendisi ilanı var, bu tercihle aday yok. Dereceler 0/1/2/3 için 234/45/22/19. 15 adayda en az bir derece-1 komşu eşleşme var. Örneğin Android adayı ve iOS ilanı 1, QA otomasyon adayı ve kalite denetimi ilanı 0. Zor negatif için ayrı etiket yok; her sıfır zor negatif sayılamaz. Ortak havuz, rollerin çoğunda tek aday ve kıdem uçlarındaki az örnek, yeni işverenlere ve başka havuzlara genellemeyi sınırlar.

## Kesintili Streamlit hatası

Olağan sırada, ters sırada ve üç konum döndürülmüş sırada önceki altı testin hepsi geçti (18/18). Buna karşılık bir tam pytest koşusunda 1.231 geçti, deneysel servis entegrasyon testi boş havuzla başarısız oldu. Bu test yeni geçici SQLite kullanır ve Streamlit oturumu gerektirmez. Veritabanındaki özet 3 sahte sayfa, 18 normalize gözlem, 12 yinelenen kayıt, 6 çakışma, 0 saklanan ilan ve 0 durum sorgusu gösterdi.

`demo_discovery()` her coğrafya isteğinde **aynı sentetik ilanın yayın zamanını yeniden hesaplıyor**. Aynı kimlikteki en son gözlemlerin alınma zamanı eşit ama `posted_at` farklı olduğunda `store_discovery()` kayıtları tutarlı biçimde reddediyor. Yeniden deneme bekleme süresi boş durumu sonraki çağrılara taşıyabiliyor. Gerçek sistem saatiyle, her seferinde yeni bir veritabanında 12 başarılı denemeden sonra 13. denemede altı çakışma oluştu. Farklı alanın altısında da yalnızca `posted_at` olduğu gözlendi.

Kontrollü yeniden üretimde alınma zamanını sabit tutup sentetik yayın zamanını mikrosaniye adımlarıyla ilerletince 6 çakışma ve 0 aktif ilan elde edildi. Yayın zamanı sabit tutulduğunda 6 ilan eklendi, 5 aktif ve 1 kapalı bulundu. Aynı karşılaştırmada asıl altı Streamlit testinin **6/6'sı başarısız, kontrol koşusunda 6/6'sı başarılı** oldu. Odaklı koşularda dış bağlantı girişimi sıfırdı. Tek başına test sırasına, gerçek sağlayıcıya, paylaşılan aday oturumuna veya model kaynağına ihtiyaç duymadan mekanizma yeniden üretildi. İlk tarihsel olayın satır düzeyindeki izi mevcut olmadığı için o çalıştırmanın kesin kimliği ayrıca doğrulanamaz.

**Önerilen dar düzeltme:** demo keşfi oluşturulurken sentetik ilanların yayın tarihini bir kez sabitleyin. Durum kontrolü ve tazelik saati ilerlemeye devam etsin. Üç sahte coğrafya sorgusunda aynı ilanların yayın zamanının aynı kaldığını test edin. Üretim SQLite çakışma korumasını koruyun. Demo yardımcısı dondurulmuş puanlama kaynakları listesinde yer almıyor.

## Bağımsız puanlama için karar

**Engelleyici uygulama hatası:** geçerli bir geçici `ranking.json` için `dataset(path, "holdout")` içindeki özyinelemeli geliştirme okuması `dict` döndürüyor, ardından `development.jobs` ve `development.candidates` okunuyor. Sonuç `AttributeError: 'dict' object has no attribute 'jobs'`. Hata model çağrısından önce gerçekleşti. Düzeltme önerisi, geliştirme verisini aynı `Dataset` tipine doğrulayıp iki tarafı aynı temsil üzerinden karşılaştırmak. Geçerli ve çakışan özel girdiler için puanlama öncesi sınır testi ekleyin. `protocol.py` manifest kapsamındadır. Düzeltme için ayrı sürüm, eşdeğer geliştirme sonuçlarının kontrolü ve yeni manifest gerekir. Mevcut manifest korunmalıdır.

Alt doğrulayıcılar yalnızca geçici, açıkça hariç tutulan örneklerle sınandı. Geçerli örnek kabul edildi; eksik ve boolean not, metin dışı ofset, ters yıl aralığı ve eski aile reddedildi. **Yanlış ama metin içinde kalan ofset, uydurma birincil rol ve eksik unvan metaverisi/pasaj dili kabul edildi.** Orijinal ibare ve kanonik etiket eşleşmesi, rol kimlikleri ve şablon alanları ayrıca kontrol edilmelidir. İnceleyici beyanları bağımsızlığı kendiliğinden ispatlamaz.

Kaynak incelemesinde holdout yolu TF-IDF dosyasını yükler, E5 kimliğini ve manifesti doğrular, yalnızca dondurulmuş ağırlıkları kullanır. A/B/C/D, başlangıç ağırlıklı E ve seçilen E için sıralama yanında gereksinim, rol ve deneyim ölçümlerini de hesaplayan yol tanımlıdır. Seçim ve katlama döngüsü geliştirmeye özeldir. Holdout'ta bu yol yürütülmedi. Tamamlanmış sonuç varsa komut reddeder. JSON önce bellekte oluşturuluyor ve `open("x")` önceki sonucu ezmiyor. Ancak kesilen yazma kısmi dosya bırakabilir; salt dosyanın varlığı başarı kanıtı değildir. Özel girdilerin hash'leri puanlama sonunda alınır; arada değişen dosyaya yanlış atıf yapılabilir. Öneri, doğrulanmış girdileri baştan hash'leyip sonuçla bağlamak, geçici dosyaya tam yazılmış doğrulanmış sonucu mevcut hedefi ezmeden yayımlamak ve geçerli sonuç şemasını ayrıca doğrulamaktır.

Dondurulmuş modelin ölçülebilmesi için ağırlık veya taksonomi değişikliği gerekmiyor. Gereksinim ve deneyim sınırlılıkları mevcut hipotezin parçası olarak değerlendirmeye alınabilir. Davranış değiştiren iyileştirmeler onaylanırsa ayrı deney ve yeni dondurma gerektirir. Bağımsız veri, insan uyumu ve nihai puanlar henüz yok. Dosya şemaları, hariç örnek, iş yükü, özel dizin ve çalıştırma komutları [inceleyici teslim kılavuzunda](HOLDOUT_REVIEWER_HANDOFF.md) yer alıyor.

## Son kontroller

28 Kasım 2026 tarihli son tam koşuda **1.232 test 52,75 saniyede geçti**. Önceki 1.231/1 sonucu ve kontrollü tekrar yukarıda ayrıca verilmiştir. Ruff, `pip check` ve `git diff --check` başarılı. Dal `feature/model-evaluation`; HEAD ve main referansları aynı başlangıç revizyonunda. Bu denetimde eklenen dosyalar bu rapor ve teslim kılavuzu. Stage A'nın önceden var olan çalışma ağacı değişiklikleri duruyor. Dondurulmuş dosya değişmedi, holdout sonuç dosyası oluşmadı. Gerçek sağlayıcıya senkronizasyon gönderilmedi. Commit, push ve merge yapılmadı.
