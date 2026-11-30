# Task 15-B.1 — Düzeltmeler ve değerlendirme bütünlüğü

28 Kasım 2026 tarihinde `feature/model-evaluation` dalında yapılan sabit ağırlıklı geliştirme deneyinde `experimental-1.2.0` yedi seçim koşulunu karşıladı. Üretim varsayılanı legacy. Bağımsız veri yazımı, kör etiketleme ve uzlaşma inceleyiciye ait; bu aşamanın çıktıları geliştirme ve mühendislik kanıtıdır.

## Başlangıç, eski sürüm ve tekrar üretim

Başlangıçta HEAD ve main `a3e87448910efcf03634c87afa06c244710b0b10` revizyonundaydı. Task 15-A/B çalışma ağacındaki değişiklikleri henüz commit edilmemişti. İlk işlem olarak özgün kaynakla `python scripts/evaluate_model_quality.py verify` çalıştırıldı. Çıktı `[0.4, 0.4, 0.15, 0.05]` ve `019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0` oldu. Kaynak ve veri dosyalarının 137 ayrı SHA-256 değeri özgün `configs/quality_freeze.json` içindedir. Önceki seçilmiş geliştirme çıktısının LF-normalize SHA-256 değeri `afbe73a90c3449e4d96f6b1d61dd2bf27a34ba1d51ad72983fb29e3af993db7f` olarak doğrulandı.

Yerel `artifacts/model-evaluation/original-1.1.0-source.zip` dosyası 148 kaynak, ayar ve sentetik girdi ile `initial-status.txt` içerir. ZIP SHA-256 değeri `06b88be90c3cb1e499614d9ff11fc16b10b0f1f26c3e14d108e6a8d95a79f594`. Arşivde özel CV, sağlayıcı metni, SQLite veya model ağırlığı yoktur. İlk manifest, geliştirme sonuçları ve tarihsel rapor ayrı saklanır. Bu yerel arşiv ve değerlendirme çıktıları Git dışındadır; başka bir makineye aktarırken korunmaları gerekir.

Geri yükleme için boş bir dizine referans revizyonunun `git archive --format=zip` çıktısını açın, üzerine doğrulanmış kaynak ZIP'ini çıkarın. Aynı Python 3.11.9 ortamında `PYTHONPATH` değerinin ilk iki yolunu geri yüklenen `src` ve proje kökü yapıp o dizinde `python scripts/evaluate_model_quality.py verify` çalıştırın. Bu adımlar ayrı geçici dizinde yürütülerek özgün özet yeniden elde edildi. Model çıkarımı için onaylı yerel `artifacts/tfidf` ve `artifacts/embeddings/models` kaynaklarını da aynı göreli konumlarda sağlayın. Eski komutlar bu geri yüklenmiş ağaçtadır. Eski ve yeni profillerin geçmiş sıralama ölçülerini bu çalışma ağacında yeniden üretmek için yürütülen sabit ağırlıklı deney, her modelin tüm toplu sıralama ölçülerini özgün JSON ile karşılaştırdı.

## Yürütücü, etiketler ve sonuç dosyası

| Önceki sorun | Düzeltme ve gözlenen kontrol |
|---|---|
| Geliştirme verisi sözlüğe dönüştürüldükten sonra `.jobs` okunuyordu. | İki veri kümesi de `Dataset` olarak doğrulanır. Kimlik ve aile kesişimi, normalize tam eşleşme, ≥0,85 yakınlık ve tüm aday–ilan puanları denetlenir. Eğitim, önceki değerlendirme ve yeni tanı aileleri de bağımsız girdiden dışlanır. |
| Geçerli ofsette yanlış teknoloji, eksik unvan alanları veya tutarsız yıl bilgisi kabul edilebiliyordu. | Pasaj dili, kategori, zorunlu alanlar, kanonik beceri ve takma adlar, Unicode yarı açık dilimi, alternatif bağlacı ve sırası doğrulanır. Yinelenen ve çelişen işaretler reddedilir. NFC/LF ve dış boşluklar, konumlar atanmadan düzenlenmelidir. Aynı sözcüğün teknik anlamı için insan kararı gerekir. |
| Bilinmeyen unvan, ikincil roller ve deneyim sınırları yeterince denetlenmiyordu. | Birincil rol kanonik kimlik veya açık `null` olabilir. İkincil roller geçerli ve benzersiz olmalıdır. Kıdem ve uzmanlık alanları zorunludur, değeri `null` olabilir. Genel, tercih, teknolojiye özgü, alternatif ve bilinmeyen süreler ayrılır. Boolean, ters aralık ve eksik alt sınır reddedilir. |
| İnceleyicinin beyanı ve uyum alanı eksik denetleniyordu. | Dört gerçek JSON boolean, süreç açıklaması ve seçilen manifestin özeti denetlenir. `agreement` ölçülmediyse `unmeasured` olur. Ölçüldüyse yöntem, değer, kişi ve yargı sayıları gerekir. Beyanın doğruluğunu inceleyici belgelendirir. |
| Doğrudan son dosyaya yazmak kesintide yarım sonuç bırakabiliyordu. Girdi özetleri puanlamadan sonra alınıyordu. | Üç dosyanın ve manifestin baytları puanlamadan önce bağlanır. Puanlama doğrulanmış bellek içi veriyi kullanır. Tam iş sıralamaları, havuz ve model kimlikleri, aile/dil metrikleri ve iç içe rapor şeması doğrulanır. Geçici dosya aynı dizinde yazılıp `fsync` ile tamamlanır. Girdiler ve manifest yeniden denetlenir; `os.link` hedefi üzerine yazmadan yayımlar. |

Geçici mühendislik testinde sentetik kodlayıcının kendi parmak izi ve kendi test manifesti kullanıldı. Çıktı ayrı bir geçici hedefte tam şemayla yeniden okundu. Yapay girdinin gerçek özel çalışmanın nihai yoluna yazılması gerekmedi. Testler eşzamanlı iki yayıncıyı, önceden bulunan hedefi, yayın kesintisini, değişen girdi baytlarını, eksik metriği ve eksik sıralamayı da kapsar. Dosya sistemi sabit bağlantıyı desteklemelidir. Başarısız veya daha önce var olan hedef ayrı incelenir. İmzalanmış bir gözetim zinciri için inceleyici doğrulanmış özel dosyaları salt okunur saklamalıdır.

## Demo güvenilirliği

Aynı sentetik ilan, üç coğrafya sorgusunda aynı gözlem zamanı fakat farklı yayın zamanlarıyla SQLite'a geliyordu. Demo keşfi artık yayın zamanını bir kez alır. Durum istekleri kendi saatini okumaya devam eder. Kontrollü saat testinde üç coğrafyada altı ilan eklendi, beşi aktif ve biri kapalı bulundu. Üretim çakışma denetimi ve gerçek sağlayıcı davranışı korunur.

## Sürümlenmiş model davranışı

Yeni deneysel profil, beceriyle ilişkilendirilebilen açık yetkinlik, uygulamalı deneyim ve bilgi ifadelerini tanır. Tercih bildiren yeterlilik başlıkları aynı ifadeyi tercih olarak kaydeder. Genel bir aday başlığı altındaki çıplak beceri belirsiz kalabilir. Rust gereksinimi, Swift kurs yan hakkı, olumsuz Türkçe yeterlilik ve gündelik İngilizce “go home” ayrı tanılardır. Go ve Golang teknik kullanımları korunur.

Haskell programlama dilleri ve OpenTelemetry DevOps/bulut kategorisine eklendi. Kısa `OTel` takma adı büyük/küçük harfe duyarlıdır. Katalog dışında kalan adlarda da açık teknoloji deneyimi genel kıdeme çevrilmez. Genel mesleki deneyim, tercih, alternatif ve yalnızca kıdem başlığı ayrı ele alınır. 0–7 yıl alt sınırı süre olarak kaydedilebilir; sayısal uygunluk bileşeni bu sıfırı olumlu deneyim kanıtı olarak kullanmaz.

Özgün ve yeni sürümler aynı aday ön işleme politikasını, ilan tarafı E5 girdisini, coğrafi uygunluğu ve iş vektörü kimliğini kullanır. Ağırlıklar getirim/beceri/deneyim/rol için 0,40/0,40/0,15/0,05; sözcüksel/anlamsal RRF 0,40/0,60 ve k=10. Eğitim korpusu ve etiketler değişmedi. Model indirme, geliştirme verisiyle eğitim veya ağırlık araması yapılmadı.

## Kontrollü geliştirme karşılaştırması

16 aday ailesi, 20 ilan ailesi ve eksiksiz 320 dereceli yargı kullanıldı. Sonuçlar aday ailesi bazında ortalamadır. Özgün ağırlıklarla Task 15-A deneysel NDCG@5 değeri 0,896004 idi; aşağıdaki iki deneysel sütun aynı seçili ağırlıkları kullanır.

| Ölçü | Legacy | 1.1.0 | 1.2.0 |
|---|---:|---:|---:|
| Precision@5 | 0,412500 | 0,462500 | 0,462500 |
| Recall@10 | 0,971875 | 0,987500 | 0,987500 |
| MRR | 0,968750 | 1,000000 | 1,000000 |
| NDCG@5 | 0,819350 | 0,912802 | 0,912802 |
| NDCG@10 | 0,857040 | 0,930221 | 0,930221 |
| Grup kesinliği | 0,358974 | 0,926829 | 1,000000 |
| Grup duyarlılığı | 0,350000 | 0,950000 | 1,000000 |
| Grup F1 | 0,354430 | 0,938272 | 1,000000 |
| Birincil rol doğruluğu | 0,615385 | 1,000000 | 1,000000 |
| Deneyim türü doğruluğu | 0,350000 | 1,000000 | 1,000000 |
| Yanlış zorunluluk oranı | 0 | 0 | 0 |
| İlk 10'da değerlendirilebilir gereksinim | %37,50 | %75,00 | %75,00 |
| İlk 10'da yalnız getirim | %13,125 | %4,375 | %4,375 |
| İlk 10'da ortalama kullanılabilir ağırlık | 0,636250 | 0,762813 | 0,762813 |

| Aday → ilan dili, NDCG@5 | Legacy | 1.1.0 | 1.2.0 |
|---|---:|---:|---:|
| EN → EN | 0,93220 | 0,93999 | 0,93999 |
| EN → TR | 0,72144 | 0,73972 | 0,73972 |
| TR → EN | 0,84272 | 0,91132 | 0,91132 |
| TR → TR | 0,83616 | 0,92039 | 0,92039 |

Yeni profil özgün 40 gereksinim grubunun tamamını buldu; eski deneysel profilde 38 doğru, 3 fazla ve 2 eksik vardı. Önceden tanımlanan kesinlik, yanlış zorunluluk, iletişim başlığına dayanıklılık, geri çağırma, legacy kazancı ve önceki deneysel sürümün NDCG toleransı koşulları sağlandı. Ayrı tanı kümesinde 19 gereksinim ve 7 deneyim örneği beklenen sonucu verdi. Tanılar geliştirme sonuçlarının paydasına eklenmedi.

## Tarihsel Jobicy karşılaştırması

SQLite dosyası `mode=ro` ve `PRAGMA query_only` ile açıldı. En son 100 kayıt içinde saklama süresi ve Türkiye/uzaktan uygunluğu ile aynı sabit sentetik aday için 46 tarihsel ilan karşılaştırıldı. 100 kaydın hiçbirinde taze aktif doğrulama yoktu. Canlı sağlayıcı sorgusu yapılmadı.

| Gösterge | 1.1.0 | 1.2.0 |
|---|---:|---:|
| Teknik beceri ifadesi / en az bir ifade taşıyan ilan | 515 / 43 | 517 / 43 |
| Zorunlu + tercih grupları | 10 + 6 | 35 + 47 |
| Beceri / deneyim / rol bileşeni bulunan ilan | 10 / 6 / 3 | 28 / 3 / 3 |
| Değerlendirilebilir gereksinimi olan ilan | 13/46 | 30/46 |
| Yalnız getirim | 31/46 | 16/46 |
| Ortalama kullanılabilir ağırlık | 0,509783 | 0,656522 |
| İlk 10'da beceri / deneyim / rol | 0 / 2 / 1 | 8 / 0 / 2 |
| İlk 10'da yalnız getirim | 7/10 | 2/10 |

İki sürümün ilk on listesinde yedi ortak ilan var; 46 ilanın 38'inin konumu değişti. Grup kimliklerinde 27 yeni zorunlu, 41 yeni tercih ve iki kaldırılmış zorunlu grup vardı. Kaynak satırları yalnız bellekte incelendi. Yeni zorunlu grupların 16'sında bir teknolojiyle deneyim, altısında sağlam bilgi, üçünde yetkinlik, birinde kullanarak deneyim ve birinde uygulamalı deneyim kalıbı bulundu. Yeni tercih gruplarının 27'sinde deneyim ifadesi, 14'ünde bölüm veya diğer bağlam vardı. Bu sayımlar kuralların hangi kanıta dayandığını gösterir. İlanların bağımsız uygunluk yargıları bulunmadığından sıralama doğruluğu ölçülmedi.

## Eksik kanıt ile eşleşmeyen tercih

Tanıda getirim 0,80, deneyim ve rol bileşenleri eksiktir. Puan kullanılabilir ağırlığa bölünür.

| Durum | Beceri puanı | Kullanılabilir ağırlık | Son puan | Kanıt sınıfı |
|---|---:|---:|---:|---|
| Değerlendirilebilir gereksinim yok | — | 0,40 | 0,80 | not_assessable |
| Zorunlu beceri eşleşmedi | 0 | 0,80 | 0,40 | insufficient_positive_evidence |
| Yalnız tercih edilen beceri eşleşmedi | 0 | 0,80 | 0,40 | insufficient_positive_evidence |
| Zorunlu beceri eşleşti | 1 | 0,80 | 0,90 | positive_observed |
| Tercih edilen beceri eşleşti | 1 | 0,80 | 0,90 | positive_observed |

Seyrek bir ilanın göreli puanı, açık tercih içeren ilanın üstüne çıkabilir. Bu davranışın kullanıcı uygunluğuna etkisi, dondurulmuş ağırlıklarla bağımsız yargılar üzerinde araştırılmalıdır. Geliştirme kümesi küçük ve bilinen örneklerden oluşuyor; kapsamdaki artış tek başına genellenebilirlik göstermiyor.

## Manifest, doğrulama ve teslim

Yeni manifest `configs/quality_freeze_15b1.json`, SHA-256 `cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38`. Altyapı sürümü `reviewed-inputs-2`, gereksinim ve süre yorumlama sürümleri 1.2.0, rol sürümü 1.1.0. Manifest 141 kaynak/veri dosyası, çalışma zamanı bağımlılıkları, geliştirme sonucu ve seçim gerekçesini bağlar. E5 revizyonu `614241f622f53c4eeff9890bdc4f31cfecc418b3`, semantik model kimliği `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953`, TF-IDF kimliği `16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`, eğitim korpusu `a75a89cfed068e307cac311b733351faae07ad7ce559e2b9466286b14c463c4a`.

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_model_quality.py verify-original
.\.venv\Scripts\python.exe scripts/evaluate_model_quality.py verify --manifest configs/quality_freeze_15b1.json
```

Tam sonuç dosyaları yerel `artifacts/model-evaluation/development-15b1.json` ve `historical-15b1.json`. İlk mühendislik karşılaştırmaları ayrı adlarda korunmuştur. Yeni manifest için geliştirme dosyası da gereklidir. Manifestteki geliştirme raporu özeti `d68819df9c21f6734c3b23d993b7d9dfb1177588805660848088a4b5ef4970fd` olarak doğrulandı. [İnceleyici kılavuzu](HOLDOUT_REVIEWER_HANDOFF.md) bağımsız yazım, doğrulama ve ilerideki tek seferlik puanlama komutlarını içerir.

Python 3.11.9 ile tam pytest koşusu 1.272/1.272 (100,59 saniye), dış ağ denetimli ikinci tam koşu 1.272/1.272 (90,81 saniye) geçti. İkinci koşuda Python soket denetimi sıfır dış bağlantı girişimi kaydetti. Ayrı geçici kaynaklarla 39 düzeltme regresyonu geçti. Önceden kesintili altı akış dahil bütün Streamlit entegrasyon testleri ve iki deneysel servis profili üç ayrı süreçte olağan, ters ve üç konum döndürülmüş sırada çalıştı. Her sırada 19/19, toplam 57/57 başarılı; üçünde de sıfır dış bağlantı girişimi. Chrome, İngilizce ve Türkçe demo akışlarını 1440, 768 ve 390 piksel genişliklerinde tamamladı; ayrı dizinde 11 ekran görüntüsü var. Dar görünüm kontrollerinde ölçülen başlık ve işveren taşması sıfır pikseldi.

Ruff, `pip check`, `git diff --check`, özgün ve yeni manifest doğrulaması geçti. Python token denetiminde eklenen yorum bulunmadı. Özgün veri ve yerel model kaynakları korundu, Git indeksinde dosya bulunmadı. Gerçek aday veya sağlayıcı metni çıktı dosyalarına eklenmedi. Nihai bağımsız `holdout.json` yolu boştur.

**B.1 değişiklikleri.** Demo saati `scripts/recommendation_demo.py` içinde düzeltildi. CLI `scripts/evaluate_model_quality.py`, değerlendirme kodu `src/careermatch/evaluation/{protocol,annotations,reference,holdout,experiment,extraction,study,freeze}.py` içinde. Sürümlü yorumlayıcı ve seçimi `matching/hybrid/{requirements,enhanced,revised}.py`, `skills/extractor.py`, `services/{recommendation,resources}.py` içinde. Tanılar `tests/fixtures/quality/diagnostics-1.2.json`, regresyonlar `tests/integration/test_corrective_hardening.py` ve `test_experimental_profile.py` içinde. Yeni manifestin satır sonları `.gitattributes` ile sabitlendi. Protokol, etiketleme kılavuzu, inceleyici teslimi, kalite geliştirmeleri ve nihai değerlendirme belgeleri güncellendi. Özel şablonlar boş tutuldu.
