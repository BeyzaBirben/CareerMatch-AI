# CareerMatch AI · Streamlit kullanım kılavuzu

## Başlatma

Depo kökünde Windows PowerShell ile çalıştırın.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Tarayıcıda `http://127.0.0.1:8501` adresini açın. Terminalde Ctrl+C sunucuyu durdurur. Doğrulama Windows, Python 3.11.9 ve Streamlit 1.67.0 ile yapıldı. Projedeki bağımlılık aralığı `streamlit>=1.40,<2`. Aralığın diğer sürümleri bu çalışmada denenmedi.

Kurulum için `.[dev,baseline]` yeterlidir. Gerçek E5 çıkarımı için `.[dev,baseline,embeddings]` ve onaylı yerel model dosyaları gerekir. Model `intfloat/multilingual-e5-small`, revizyonu `614241f622f53c4eeff9890bdc4f31cfecc418b3` ve vektör boyutu 384'tür. Ana sayfa modeli yüklemez. Gerçek Jobicy kayıtlarını kullanmak için Sistem durumu sayfasından yerel depoyu hazırlayabilirsiniz. [Kurulum](SETUP.md) · [Model kurulumu ve doğrulama](../README.md)

## Ekranlar ve iş akışı

Koyu lacivert kenar çubuğu, açık renkli çalışma alanı ve tek sütuna inebilen kartlar aynı akışı masaüstünde ve dar ekranda sunar. İngilizce ilk açılış dilidir. **Language / Dil** seçimi uygulama etiketlerini değiştirir. Servisin ilan açıklaması için tercih edilen dil ayrı seçilir. İlanın özgün başlığı ve işveren adı korunur.

| Sayfa | Kullanım |
|---|---|
| Genel bakış | Kendi belgenizle başlayın veya açıkça çevrimdışı demoyu seçin. |
| CV analizi | En fazla 5 MiB büyüklüğünde, metin içeren bir PDF veya DOCX seçin. Analiz düğmesi mevcut belge doğrulayıcısını ve beceri çıkarımını çalıştırır. Okunamayan veya yetersiz metinli belgede ekrandaki yönlendirmeyi izleyin. |
| Beceriler ve profil | Olumlu, olumsuz, öğrenme aşamasındaki ve belirsiz ifadeleri inceleyin. Tespit edilen becerileri kabul edebilir, hariç tutabilir veya katalogdan ek becerileri onaylayabilirsiniz. Önerilen roller ayrı gösterilir. |
| İş tercihleri | Hedef rolü, varsa deneyim yılını, ülkeyi, şehri, uzaktan çalışma tercihini, istihdam türünü, ilan yaşı üst sınırını, açıklama dilini ve sonuç sayısını onaylayın. Varsayılan 10, üst sınır 50'dir. Boş deneyim alanı bilinmeyen değer olarak kalır. |
| İş eşleşmeleri | **Eşleşmeleri oluştur** onaylanmış tercihlerle tek servis çağrısı yapar. Kartlarda sıra, işveren, konum kanıtı, yayın ve son açık ilan kontrol zamanları bulunur. Gerçek ilanlarda doğrulanmış özgün Jobicy bağlantısı açılabilir. |
| Beceri açığı analizi | Dönen ilanlar içinde beceri şartları değerlendirilebilenlerin sayısını gösterir. Eşleşen ve kanıt bulunamayan becerilerin sıklığı yalnızca bu payda üzerinden hesaplanır. |
| Sistem durumu | İzinler, depo, güncel ve süresi dolmuş kayıt sayıları, eşitleme zamanları, ilan vektörleri, modelin yüklenme durumu ve son oturum isteğinin sayaçları gösterilir. Sayfayı açmak eşitleme veya çıkarım başlatmaz. |
| Yöntem | TF-IDF, çok dilli E5, ağırlıklı karşılıklı sıra birleşimi ve kullanılan bileşen ağırlıkları açıklanır. |

**Göreli sıralama puanı** o çağrıda sıralanan havuz içindeki sırayı yorumlamak içindir. Kartta puanın yanında kullanılabilen bileşenlerin toplam ağırlığı görünür. Yalnızca metin benzerliği bulunan ilanda mesleki yeterlilik uyumunun saptanamadığı belirtilir. Ayrıntılarda sözcüksel ve semantik puanlar, beceri, rol ve deneyim bileşenleri, neden kodları, açıklama kapsamı ve dört beceri grubu yer alır. Değerlendirilemeyen bileşen ayrı gösterilir. Servis tanıdığı ilan rolünün adını döndürmediğinde arayüz bu sınırı belirtir.

## Kaynaklar ve güncellik

- **Jobicy · yerel veritabanı** başlangıç seçeneğidir. Öneri isteği varsayılan olarak yerel, izinli ve yakın zamanda açık olduğu doğrulanmış ilanları kullanır. Türkiye, Anywhere ve EMEA mühendislik akışlarının uzaktan ilanları kapsanır.
- **Süresi geldiyse Jobicy eşitlemesine izin ver** tercihini onaylayıp öneri istediğinizde senkronizasyon kararını mevcut servis verir. Dört saatlik hedef, bir saatlik asgari aralık, devam eden işlem, sağlayıcı bekleme süresi ve ortak istek bütçesi geçerlidir. Sonuç ertelenebilir. Lever ve Greenhouse devre dışıdır.
- **Çevrimdışı demo · yerel E5** proje içindeki sentetik CV ve ilanlarla gerçek modeli çalıştırır. **Test kodlayıcı** seçeneği deterministik vektörleri kullanır. Her iki modda da sağlayıcı aktarımı yerel taklittir. Her mod kendi geçici SQLite deposunu kullanır. Örnek ilanlar için dış başvuru bağlantısı sunulmaz.
- Eşleşmeler ve beceri açığı sayfaları her yeniden çizimde altı saatlik aktiflik süresini ve seçilen havuzun güncel parmak izini kontrol eder. Süresi dolan, izni kaldırılan veya içeriği değişen bir kayıt sıralamayı geçersiz kılarsa kartlar gizlenir. Yeni sıralamayı kullanıcı başlatır. Açık ve hareketsiz bir tarayıcı sekmesi için arka planda zamanlayıcı çalışmaz.
- Boş depo, güncel açık ilanın kalmaması, coğrafi belirsizlik, uyumsuz filtreler, ertelenen istek, yüklenemeyen model veya sıralama sırasında değişen havuz ayrı mesajlarla gösterilir. Bütçe dışında kalan ilanlar varsa sayıları havuz özetinde yer alır. [İlan güncelliği](JOB_STORAGE.md) · [Servis sözleşmesi](RECOMMENDATION_SERVICE.md)

## Mimari ve gizlilik

`app.py` giriş noktasıdır. `src/careermatch/ui/app.py` gezinmeyi, yüklemeyi ve tercihleri yönetir. `session.py` içindeki `Workflow` oturumun belgesini, beceri kararlarını, seçeneklerini ve sonucunu tutar. `resources.py` servis örneklerini yönetir ve havuzun geçerliliğini denetler. `results.py` servis sonuçlarını ve tanı bilgilerini sunar. `i18n.py` iki dilin metinlerini, `.streamlit/config.toml` temayı ve sunucu ayarlarını içerir.

`st.cache_resource` anahtarı yalnızca veri kaynağına bağlıdır. Servis ve model örnekleri süreç içinde yeniden kullanılır. Aday bilgileri `st.session_state` içindedir. Yeni CV önceki analiz ve sonuçları, ilgili beceri veya tercih değişikliği önceki istek onayını ve sonuçlarını geçersiz kılar. Dil değişikliği ve sayfadan çıkış oturumdaki seçimleri korur. [Kaynak önbelleği](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_resource) · [Oturum durumu](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state) · [Widget yaşam döngüsü](https://docs.streamlit.io/develop/concepts/architecture/widget-behavior)

**Aday verilerini temizle** belge, analiz, tercihler ve önerilere ait oturum referanslarını bırakır ve yükleme aracını sıfırlar. Diğer tarayıcı oturumları, paylaşılan modeller ve izinli ilan vektörleri kullanılmaya devam eder. Aday işlemesi uygulama sunucusunda gerçekleşir. SQLite yalnızca izinli ilan verileri ve ilan vektörleri için kullanılır. Temizleme işlemi fiziksel belleğin güvenli silinmesini garanti etmez. Sekmenin yenilenmesi veya bağlantının kesilmesi aday oturumunu sıfırlayabilir.

Aday ifadeleri ve işveren içeriği düz metin olarak gösterilir. HTML başlığına eklenen ilan adı kaçışlanır. Özgün ilan bağlantısı sözleşme ve Jobicy adres denetiminden geçer. Dosya türü ve boyutu arka uçta da doğrulanır. [Dosya yükleme](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader) · [Yapılandırma](https://docs.streamlit.io/develop/api-reference/configuration/config.toml) · [Tema](https://docs.streamlit.io/develop/concepts/configuration/theming)

## 26 Kasım 2026 tarayıcı ve model doğrulaması

Yerel Streamlit sunucusunda gerçek Chrome ile sentetik Türkçe DOCX, İngilizce PDF ve bozuk PDF yüklendi. Beceri onayı, hedef rol, ülke, deneyim, kartlar, ayrıntılar, beceri açığı, sistem durumu ve oturum temizleme çalıştırıldı. Dil değişiminde kaynak seçicinin aynı değeri yeniden göndermesi için bir düzeltme yapıldı. Tarayıcıda dil değiştirildikten sonra önceki sonucun Türkçe etiketlerle açıldığı doğrulandı. Masaüstü görünümü 1440 × 1000, dar görünüm 390 × 844 pikseldi. Dar görünümde belgenin ölçülen genişliği 390 pikseldi. Ek yerleşim kontrolünde tarayıcıdaki sentetik kartın başlığı ve işveren metni uzun İngilizce/Türkçe örneklerle değiştirildi. Her ikisi de satıra sarıldı ve ölçülen yatay taşma sıfır pikseldi.

Sabit sentetik aday Python, FastAPI ve SQL becerilerini onayladı. Backend Developer, Türkiye, uzaktan çalışma, iki yıl deneyim ve 10 öneri seçildi. Aşağıdaki süreler servisin kendi öneri çağrısı ölçümleridir.

| Kaynak ve çağrı | Uygun / sıralanan / dönen | Süre (sn) | İlan vektörü isabet / eksik | TF-IDF / E5 başlatma | Sağlayıcı girişimi |
|---|---:|---:|---:|---:|---:|
| Mevcut Jobicy SQLite, ilk yerel çağrı | 47 / 47 / 10 | 14,124 | 47 / 0 | 1 / 1 | 0 |
| Aynı aday ve depo, tekrar | 47 / 47 / 10 | 5,549 | 47 / 0 | 0 / 0 | 0 |
| İzole sentetik depo, gerçek E5, ilk çağrı | 3 / 3 / 3 | 16,321 | 0 / 3 | 1 / 1 | 4 yerel taklit |
| Aynı demo, hazır kaynaklarla tekrar | 3 / 3 / 3 | 0,213 | 3 / 0 | 0 / 0 | 0 |

Gerçek depoda o anda 136 güncel açık ilan vardı. Türkiye tercihi için 47 ilan uyumlu, 49 ilan uyumsuz ve 40 ilan coğrafi açıdan doğrulanamaz durumdaydı. İlk 10 sonucun sekizinde yalnızca metin benzerliği sıralamayı destekledi. Taze ilanlar yeterli olduğu için Task 14 tarayıcı doğrulaması yeni bir dış Jobicy eşitlemesi başlatmadı. Demo havuzunda altı kaydın beşi günceldi. Dönen üç ilandan birinde beceri şartları değerlendirilebildi. Bu ölçümler belirtilen aday, havuz ve yerel makineye aittir.

## Yeniden doğrulama

1. Ana sayfadan çevrimdışı demoyu açın. Sentetik CV kullanın veya sentetik PDF/DOCX yükleyin ve analiz edin.
2. Becerileri ve hedef rolü açıkça seçin. Ülke alanına Türkiye girin. Tercihleri onaylayıp eşleşmeleri oluşturun.
3. Bir kartın ayrıntılarını ve beceri açığı paydasını inceleyin. Sistem durumundan dili değiştirip aynı eşleşmeleri açın.
4. Pencereyi daraltın ve kenar çubuğunu kapatın. Aday verilerini temizleyin. Eşleşmeler sayfası yeniden CV analizi istemelidir.
5. Gerçek yerel doğrulama için Jobicy kaynağını seçin, analizi ve tercihleri yeniden tamamlayın. Eşitleme iznini boş bırakın. Depoda güncel uygun kayıt varsa öneri ve tanı bilgilerini inceleyin. Güncellik süresi dolduysa ilgili boş durum mesajı beklenir.

Sentetik ekran görüntüleri yerel `artifacts/streamlit-ui/` klasöründedir. Dosyalar Git dışında tutulur.

| Görünüm | Dosya |
|---|---|
| Genel bakış, CV, profil | `01-overview.png`, `02-resume.png`, `03-profile.png` |
| Tercihler, eşleşmeler, ayrıntılar | `04-preferences.png`, `05-matches.png`, `06-details.png` |
| Beceri açığı, sistem durumu | `07-gaps.png`, `08-status.png` |
| Türkçe ve dar ekran | `09-turkish.png`, `10-narrow.png` |
| Yöntem ve model akışı | `11-methodology.png` |

İlk uygulama doğrulamasında hedefli test komutu `python -m pytest -q tests/integration/test_app.py tests/integration/test_streamlit_app.py tests/unit/ui` ile 19 test geçti. Kapsam iki dilde sekiz sayfa, yükleme, açık onay, oturum yalıtımı, kaynakların yeniden kullanımı, güvenilmeyen başlıklar, kontrollü hata ve tekrar deneme, süresi dolmuş sonuçlar ve iznin kaldırılmasını içerir. [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)

Tam `python -m pytest -q` koşusunda 1.212 test geçti. Dış bağlantı ve DNS girişimlerini süreç içinde engelleyen ikinci koşuda da 1.212 test geçti ve dış ağ girişimi sayacı sıfır kaldı. Önceki 1.194 teste 18 test eklendi. `python -m ruff check .`, `python -m pip check` ve `git diff --check` kontrolleri başarılıydı.

## Commit öncesi arayüz ve tarayıcı incelemesi

İlk kayıtlarda 07 ve 08 görüntülerinin ana alanındaki piksellerin %98,85’i, 08 ve 09 görüntülerindekilerin %98,92’si aynıydı. Karşılaştırma sol menüyü ve üst araç çubuğunu dışarıda bıraktı. Önceki betik başlığı bulunca, kaydırma konumu hâlâ eski karttayken görüntüyü alabiliyordu. İlk açılıştaki boş düğmeler ve kısmen çizilmiş eşleşme kartı da kararlı karede görülmedi. Yerleşim tamamlandıktan sonra yanlış sayfada kalma veya Türkçe gezinirken önceki İngilizce sayfanın açık kalması tekrar üretilemedi.

Ana alandaki beceri menüsünün açılma geçişinde üst katman opaklığı yaklaşık 0,10 olarak ölçüldü. Geçiş bittiğinde hem açık hem koyu menü opaklığı 1 oldu. Ana menüde metin/zemin renkleri `#172B44 / #F7F9FC`, kenar çubuğunda `#F1F6FD / #243D59` olarak ölçüldü. Standart klavye etkileşimi korunur. Açık menüler ekran görüntüsü alınmadan önce kapatılır.

- **Genel bakış ve CV** ekranları dört adımlı akışı, altı özellik kartını ve analizden gelen beceri, rol ve uyarı sayılarını gösterir. Profilde kabul, hariç tutma, ek onay ve belirsiz kanıtlar ayrı sayılır. Kategori dağılımı taksonomideki benzersiz tespitlerden türetilir.
- **Tercihler** hedef rol, deneyim, konum, çalışma ve öneri ayarlarına ayrılır. Onaydan sonra bir değer değişirse kullanıcıya yeniden onay ve yeni öneri gerektiği bildirilir.
- **Eşleşmeler** güncel, uygun, sıralanan ve dönen ilan sayılarını özetler. Sentetik kartta işverenin yanında “Sentetik demo” yazılır. Simüle edilen açık ilan kontrolü ve eşitleme ayrıca etiketlenir. Ayrıntılarda ham TF-IDF, E5 ve birleşim değerleri gösterilir. Hibrit bileşen çubuklarında sayı, nominal ağırlık ve eksik kanıt açıkça görülür.
- **Beceri açığı** görünümünde payda değerlendirilebilir ilan sayısıdır. Alternatif şart grupları tek gözlem olarak kalır. **Sistem durumu** güncel depo sayılarını geçmiş eşitleme, model, önbellek ve oturum tanılarından ayırır. **Yöntem** sayfası yerel modelin adını ve sıralama adımlarını gösterir.

### Görüntüleri yeniden üretme

Depo kökünde bir terminalde yerel sunucuyu başlatın.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8526 --server.headless true
```

İkinci terminalde Node.js, erişilebilir bir `playwright-core` modülü, Chrome ve yerel E5 bulunan ortamla aşağıdaki komutu çalıştırın. Modül Node arama yolunun dışındaysa `CM_PLAYWRIGHT` değerine kurulu modül dizinini, `CM_CHROME` değerine Chrome yürütülebilir dosyasını verin. Varsayılan Python yolu `.venv/Scripts/python.exe`, isteğe bağlı ayarı `CM_PYTHON`'dur. Başka bir port için `CM_UI_PORT` sunucu portuyla aynı olmalıdır.

```powershell
node scripts/verify_streamlit_ui.cjs
```

Betik sentetik CV’leri bellekte üretir, izole demo kaynağını kullanır ve harici tarayıcı isteklerini reddeder. Her çekimde sayfaya ve dile özgü içerik, yükleme durumu, menülerin kapanması, hedefin ekrandaki konumu ve art arda aynı iki görüntü karesi kontrol edilir. Beklenen içerik oluşmazsa betik hata verir. 11 PNG, `artifacts/streamlit-ui/` altında Git dışında kalır. Terminalde Ctrl+C yerel sunucuyu kapatır. [Tarayıcı betiği](../scripts/verify_streamlit_ui.cjs)

Chrome doğrulaması 1440 × 1000, 768 × 1024 ve 390 × 844 boyutlarında yapıldı. Dar ekranlarda form ve menüler, öneri kartları, açılmış bileşenler ve beceri grafikleri denetlendi. Ek yerleşim denemesinde, tarayıcıdaki sentetik başlık ve işveren alanına uzun İngilizce/Türkçe örnekler yerleştirildi. Her iki genişlikte bu alanların yatay taşması 0 pikseldi.

Son durumda 23 odaklı arayüz testi geçti. Önceki 1.212 teste dört regresyon eklendi. Tam koşuda **1.216 test 43,83 saniyede**, harici ağ engelli koşuda **1.216 test 42,76 saniyede** geçti. Engellenen dış bağlantı girişimi sayısı sıfırdı. Ruff, bağımlılık ve Git farkı kontrolleri başarılıydı. Bu incelemede yeni canlı Jobicy eşitlemesi yapılmadı.

## Sınırlar ve sonraki çalışma

Metin tabanlı belgeler desteklenir. OCR kapsam dışındadır. Streamlit'in yerleşik dosya seçme ve araç çubuğu metinlerinin bir bölümü tarayıcıda İngilizce kalabilir. İlan yorumu kaynak metnin kapsamına bağlıdır. Göreli puanların bağımsız doğruluk veya işe alınma olasılığı olarak yorumlanması için ölçüm yapılmadı. Task 15 bağımsız değerlendirme, rol ve şart tanıma kapsamı ile model karşılaştırmasına ayrılmıştır. Task 16 son güvenlik incelemesini ve dağıtımı kapsar.

## Task 15 evaluation context

The web application continues to use the legacy service profile. The [development study](FINAL_MODEL_EVALUATION.md) records the experimental model and independent review status.


## Task 16-D frontend validation

Image-only resumes carry the parser's OCR warning through the service to the upload page. Connected Matches and Skill gap pages check the saved local snapshot every 15 seconds. Invalidating a snapshot preserves the candidate and confirmed preferences. The user explicitly requests a new ranking. Methodology now reports the frozen exploratory aggregates and their review limitations.

The [frontend validation](FINAL_FRONTEND_UX_VALIDATION.md) and [Chrome verification record](FINAL_BROWSER_TEST_RESULTS.md) describe the current eight-page workflow, controlled clock, browser commands and ignored final screenshot directory. Earlier screenshot counts and commands above refer to the Task 14 run.
