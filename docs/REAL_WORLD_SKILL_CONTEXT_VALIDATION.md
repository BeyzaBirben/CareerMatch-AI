# 17-D · İki dilli beceri bağlamı doğrulaması

15 Aralık 2026 · `fix/skill-context-interpretation` · Başlangıç `939d6d5`

## Deney düzeni

Kod değişikliğinden önce altı kurgusal adayın PDF ve DOCX sürümlerini ve bir taranmış PDF'yi yerel test paketinden belleğe okuduk. Aynı 13 girdiyi değişiklikten sonra tekrar işledik. Her metinli belge için `CandidateService.analyze_resume` ile ayrıştırma, beceri çıkarımı ve otomatik rol önerilerini çalıştırdık. Tanılama indirme işleviyle bellekte ZIP oluşturduk. Profildeki becerileri `candidate_analysis.json` ile karşılaştırdık. Her kanıt aralığını temizlenmiş metindeki özgün eşleşmeyle doğruladık.

Bağımsız regresyon örnekleri farklı cümleler ve beceri sıraları kullanır. İlk çalıştırmada 71 testin 22'si başarısız oldu. Bunlar arasında iki kusurun dört belge testi ve iki ilan listesi testi de vardı. Kaynak değişikliğinden sonra ek sınır örnekleriyle kapsam genişletildi. Git'e CV veya rapor eklenmedi.

## RW01 · Teknik isim ve öğrenme niyeti

`SkillMatcher` çakışan eşleşmelerde önceliği uzun ifadeye verir. Önceki `TextContext` her becerinin iki tarafında aynı cümlecik içinde 100 karaktere kadar arama yapıyordu. Bir başka eşleşmenin içindeki “Learning” sözcüğü, komşu beceriler için öğrenme sinyali olabiliyordu. Liste kuralından önce çalışan bu kontrol nedeniyle aynı becerinin farklı geçişleri farklı etiketler aldı.

| İngilizce ML adayı | PDF ve DOCX sonuçları |
| --- | --- |
| Önce, 3 olumlu | Machine Learning, XGBoost, PyTorch |
| Sonra, 9 olumlu | Machine Learning, Python, Deep Learning, PyTorch, Scikit-learn, Pandas, NumPy, XGBoost, Git |
| Son öğrenme ve olumsuzluk | Yalnızca TensorFlow öğrenme aşamasında. Kubernetes olumsuz. |
| Otomatik roller | Önce öneri yoktu. Son sıra AI Engineer, Machine Learning Engineer, Data Scientist. |

Beklenen Machine Learning Engineer iki biçimde de ikinci sırada. Rol planlayıcısı, başlık normalizasyonu ve sıralama ağırlıkları korunmuştur.

## RW02 · Eksik kayıt ile eksik beceri

Önceki son ek deseni “eksik” sözcüğünü tek başına olumsuz kanıt sayıyordu. Pandas beceri listesinde olumlu, eksik kayıtların incelendiği kullanım cümlesinde olumsuz işaretleniyordu. Çıkarıcı olumlu kimliklerden olumsuz kimlikleri çıkardığı için Pandas son kümeden düşüyordu.

| Türkçe veri analisti | PDF ve DOCX sonuçları |
| --- | --- |
| Önce, 7 olumlu | Python, SQL, PostgreSQL, NumPy, Matplotlib, Data Analysis, Jupyter |
| Sonra, 8 olumlu | Python, SQL, PostgreSQL, Pandas, NumPy, Matplotlib, Data Analysis, Jupyter |
| Son öğrenme ve olumsuzluk | Machine Learning öğrenme aşamasında. Apache Spark olumsuz. |
| Otomatik roller | Her iki çalışmada Data Analyst, Database Developer, Python Developer. |

Pandas bağlam gerektiren bir addır. Yanlış olumsuzluğu kaldırmak tek başına kullanım cümlesini belirsiz bırakıyordu. “Pandas ile eksik kayıtları inceledim” örneğinde araç ve eylem ilişkisi artık olumlu kullanım kanıtı sağlar. Tek başına “Pandas” belirsiz kalır. “Pandas bilgim eksik” ve “Pandas konusunda deneyimim yok” olumsuz kalır. Liste ile gerçek olumsuzluk çeliştiğinde iki kanıt korunur, çelişki uyarısı üretilir ve beceri otomatik kümeye alınmaz.

## Uygulama ve paylaşılan yorumlayıcı

- Sıralı eşleşmeler, yalnızca boşluk, liste ayıracı veya desteklenen bağlaçlarla bağlı olduklarında birlikte ele alınır. Öğrenme ve olumsuzluk ipuçları bu grubun dışında, komşu eşleşmeler ve cümlecik sınırlarıyla kısıtlanmış metinde aranır. Grup kenarındaki pencere en çok 100 karakterdir. Özgün metin, taksonomi, eşleşme sınırları ve kanıt konumları değişmez.
- İngilizcede doğrudan öğrenme hedefi ve açık fiil kalıpları, Türkçede “öğreniyorum” gibi yüklemler dikkate alınır. “Currently learning Machine Learning” öğrenme niyetini korur. “Experienced in Python and currently learning Redis” yalnızca Redis'i öğrenme olarak işaretler. “Built reinforcement learning systems in Python” içinde Python olumludur.
- “Eksik” ve “missing” için yetkinlik ifadeleri ve doğrudan eksiklik bildiren yüklemler ayrılır. Eksik kayıt, değer veya yazılım işlevi üzerinde çalışmak tek başına beceri eksikliği sayılmaz.
- Çok satırlı metin, Türkçe karakterler, değişken boşluklar, koordineli listeler, açık çelişkiler, belirsiz React ve Pandas kullanımları, C, C++, C#, Java ve JavaScript ayrımları denetlendi.
- Aday kanıtı yeniden çıkarıldığında aynı bağlam kuralları kullanılır. İlan açıklamalarında `RequirementInterpreter` da bu çıkarıcının etiketlerini tüketir. Mevcut araştırma profilleri de ortak çıkarıcıyı kullanır. İlan kuralları değiştirilmedi. Bununla birlikte “Required Skills: Python, Machine Learning and Deep Learning” içindeki üç beceri artık zorunlu, “Preferred Qualifications: Git and Machine Learning” içindeki iki beceri tercih edilen olarak korunuyor. Önceden komşu teknik isimler bazı grupları belirsizleştiriyordu. Açık “not required” ve öğrenme bağlamları ayrıca kontrol edildi.
- Düzeltilen aday veya ilan kanıtı, aynı sıralama formülüyle farklı sonuçlar doğurabilir. Bu çalışmada 224 ilanlık canlı havuz yeniden sıralanmadı. Operasyonel veritabanına ve canlı sağlayıcılara erişilmedi.

## Diğer adaylar ve tanılama

Kurgusal test paketindeki diğer dört adayın iki biçiminde de sıralı beceri listeleri, geçiş durumları, rol önerileri ve standartlaştırılmış aday JSON'u için karşılaştırılan SHA-256 önekleri aynı kaldı.

| Aday | Olumlu beceri sayısı | İlk rol |
| --- | ---: | --- |
| Backend EN | 8 | Backend Developer |
| Frontend EN | 9 | Frontend Developer |
| DevOps TR | 11 | DevOps Engineer |
| Flutter Junior TR | 6 | Flutter Developer |

Taranmış PDF her iki çalışmada da `insufficient_resume_text`, `NO_EXTRACTABLE_TEXT` ve `OCR_REQUIRED` verdi. Tanılama şeması 1.0 korundu. Bağımsız PDF ve DOCX testlerinde olumlu, öğrenme, olumsuz ve belirsiz gruplar ayrı doğrulandı. Belirsiz grup için “Redis?” kullanıldı. Adayın otomatik tespiti kullanıcı onayına dönüştürülmedi. Özel dosya adı ve özgeçmiş metni için eklenen kontrol işaretleri arşivde görülmedi.

## Doğrulama

Hedefli 578 test geçti. Önceki 1.382 teste 46 bağlam, 4 belge ve 5 ilan testi eklendi. Çevrimdışı iş akışı 1.437 test topladı. Tamamı 81,77 saniyede geçti. Dış ağ girişimi sayısı sıfırdı. Ruff, paket uyumu ve Git boşluk kontrolleri geçti.

```powershell
python -m scripts.run_offline_tests -q tests/unit/test_bilingual_skill_context.py tests/integration/test_bilingual_resume_context.py tests/unit/hybrid/test_requirements.py
python -m scripts.run_offline_tests --collect-only -q
python -m scripts.run_offline_tests -q
python -m ruff check .
python -m pip check
git diff --check
git diff --cached --exit-code
```

[Korunan ortamın doğrulama prosedürleri](HISTORICAL_REPRODUCIBILITY.md) ayrı yorumlayıcı ve tarihsel kaynak kopyasıyla çalıştırıldı. Her hücre işlem çıkış kodunu gösterir.

| Tarihsel işlem | Önce | Sonra |
| --- | ---: | ---: |
| Özgün model kalitesi kaydı, `verify-original` | 0 | 0 |
| 15-B.1 manifesti ile `verify` | 0 | 0 |
| Keşifsel sonuç için `verify` | 0 | 0 |
| Ayrı geri yükleme üzerinden `verify_restored.py` | 0 | 0 |

Tarihsel sonuçlar özgün uygulama sürümüne aittir. Özel veri yeniden puanlanmadı. Dondurulmuş manifestler ve değerlendirme kayıtları yeniden üretilmedi. Bu doğrulamalar güncel uygulama için yeni bilimsel başarı ölçümleri sağlamaz.

## Kapsam ve karar

RW01 ve RW02 bildirilen kurgusal CV örnekleri ve regresyon testleri kapsamında kapatılabilir. Yöntem sözlük ve kurallara bağlıdır. Dolaylı anlatımlar, yeni fiil biçimleri, uzun cümlecikler, satıra bölünen teknik isimler ve sıra dışı bağlaçlar yanlış sınıflandırılabilir. Sonuçlar yeni aday gruplarında genelleme veya canlı ilan sıralamasında iyileşme kanıtı sunmaz.
