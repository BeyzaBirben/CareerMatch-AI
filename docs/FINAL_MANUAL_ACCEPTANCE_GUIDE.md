# Son Manuel Gerçek İlan Kabul Testi Kılavuzu (Aşama B)

Bu kılavuz, proje sahibinin kendi yerel makinesinde **açıkça yetkilendirilmiş** canlı Jobicy akışı üzerinden nihai gerçek dünya kabul testini (Görev 17-I · Aşama B) yürütmesi için hazırlanmıştır. Otomatik test ve mühendislik doğrulamaları (Aşama A) bu canlı testi başlatmamıştır.

## 1. Ön Koşullar ve Veri Güvenliği

- Yerel model ağırlıkları (`intfloat/multilingual-e5-small`, revizyon `614241f622f53c4eeff9890bdc4f31cfecc418b3`) ve onaylı TF-IDF artefaktı (`artifacts/tfidf/16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821.json`) kurulu olmalıdır.
- Çevrimdışı test kancaları etkin olmamalıdır (canlı Jobicy erişimine yalnızca kullanıcının açık eşitleme onayı ile izin verilir).
- Canlı Jobicy ilan açıklamalarını dışarı aktarmayın veya yeniden dağıtmayın. Mevcut tanısal ZIP arşivleri bilerek tam ilan açıklaması içermez; bir ilanın gerçek gereksinim doğruluğunu elle incelemek gerektiğinde yalnızca öneri kartındaki veya `recommendations.json` içindeki özgün `https://jobicy.com/jobs/...` bağlantısını kendi tarayıcınızda açarak özgün ilanı yerelde okuyun.

## 2. Uygulamanın Başlatılması ve Sürecin Korunması

Depo kök dizininde tek bir Streamlit süreci başlatın ve **yedi test adımı bitene kadar süreci kapatmayın**:

```powershell
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

**Süreç yaşam döngüsü notu:**

- 01–07 aday adımlarının tamamını aynı açık tarayıcı/sunucu sürecinde yürütün. Süreci kapatmak süreç içi `JobInterpretationCache` önbelleğini sıfırlar.
- Bir sonraki adaya geçmeden önce yalnızca **Aday verilerini temizle / Clear candidate data** düğmesini kullanın; bu işlem aday profili, seçimler ve önceki sonuçları silerken yalnızca ilana dayalı yorumlama önbelleği kayıtlarını (`JobInterpretationCache`) korur.

## 3. Kaynak Seçimi, Eşitleme Yetkilendirmesi ve Havuzu Koruma

1. Sol yan paneldeki kaynak seçicisinden **Canlı Jobicy / Live Jobicy** (`live`) kaynağını seçin (varsayılan üretim davranışını test etmek için demo kaynağına geçmeyin).
2. **Ne zaman Jobicy eşitlemesine izin verilmelidir?**
   - **Yalnızca 01. aday (`01_Backend_EN.pdf`)** çalışmasında **İş tercihleri / Job preferences** ekranında **"İzin verilen zamanda canlı ilanı yenile"** (`live_if_due`) seçeneğini işaretleyin. Bu ilk istek güncel Jobicy havuzunu çeker, depolar ve embedding + yorumlama önbelleklerini ısıtır.
   - **02–06. adaylarda ve ikinci geçişlerde** aynı yakın zamanda doğrulanmış havuzu koruyabilmek için yenileme kutusunu **işaretlemeyin** (yerel havuzu kullanın). Böylece eski/yeni aday sonuçları aynı güncel ilan kümesi üzerinde karşılaştırılabilir.
   - Eğer 6 saatlik gözlem süresi test oturumu boyunca dolarsa yalnızca zorunlu olduğunda tek bir yenilemeye izin verin ve bunun yeni havuz oluşturduğunu not edin.

## 4. Ortak Ayarlar, Profil ve Sıralama Politikası

Aşağıdaki ortak ayarları tüm 6 adayda koruyun (varsayılan üretim davranışı değerlendirilecektir):

- **Etkin eşleştirme profili:** `legacy` (uygulama varsayılanı: `0.50` getirim, `0.35` beceriler, `0.10` deneyim, `0.05` rol).
- **Sıralama politikası (`Ordering policy`):** `Legacy (default)` (`legacy`). *(İsteğe bağlı karşılaştırma yapmak isterseniz yalnızca ana 7 arşivi aldıktan sonra ayrı adlandırılmış ek raporlarda deneysel politikaları seçin.)*
- **Coğrafi ve çalışma filtreleri:**
  - İlk karşılaştırmalı ana geçiş (**Senaryo A — Kıdem filtresi kısıtsız**): **Yalnızca uzaktan / Remote only** = Açık (`True`), Ülke = boş, Şehir = boş, İstihdam türü = boş, Maksimum ilan yaşı = boş, **Kıdem seviyeleri (`Seniority levels`)** = boş (tüm seviyeler), **Sonuç sayısı (`Max results`)** = `10`.
  - Eski raporlarla ortak ayarları koruyarak ilk 6+1 arşivi bu **Senaryo A** kurallarıyla alın; istenirse ayrıca **Senaryo B (kıdem filtreli)** ek çalıştırmasını ayrı dosya adlarıyla kaydedin.

## 5. Adaylar, Deneyim Değerleri ve Beceri İnceleme Sırası

`CareerMatch_AI_Test_CV_Paketi.zip` içindeki kurgusal CV dosyalarını sırayla test edin. Her adaydan önce **Aday verilerini temizle** düğmesine basın, ardından aşağıdakileri uygulayın:

| Sıra | Dosya (`PDF` ve gerekirse `DOCX`) | Arayüz Dili | Hedef Rol (`Selected roles`) | Deneyim Yılı | Beceriler ve Profil Kontrolü |
|---|---|---|---|---:|---|
| **01** | `01_Backend_EN.pdf` *(ve `.docx` kontrolü)* | EN | `Backend Developer` | `2` | 8 olumlu beceriyi onaylayın (`Python`, `FastAPI`, `PostgreSQL`, `SQL`, `Docker`, `Git`, `REST API`, `Pytest`). Öğrenilen `Redis` ve olumsuz `Kubernetes` ifadelerinin otomatik eklenmediğini doğrulayın. |
| **02** | `02_Frontend_EN.pdf` | EN | `Frontend Developer` | `1` | 9 olumlu beceriyi onaylayın (`React`, `TypeScript`, `JavaScript`, `HTML`, `CSS`, `Tailwind CSS`, `Git`, `Unit Testing`, `REST API`). Olumsuz `Angular`'ı hariç tutun. |
| **03** | `03_ML_EN.pdf` | EN | `Machine Learning Engineer` | `3` | 9 olumlu beceriyi onaylayın (`Python`, `Machine Learning`, `Deep Learning`, `PyTorch`, `Scikit-learn`, `Pandas`, `NumPy`, `XGBoost`, `Git`). Öğrenilen `TensorFlow` ve olumsuz `Kubernetes`'i eklemeyin. |
| **04** | `04_Data_Analyst_TR.pdf` | TR | `Data Analyst` | `2` | 8 olumlu beceriyi onaylayın (`Python`, `SQL`, `PostgreSQL`, `Pandas`, `NumPy`, `Matplotlib`, `Data Analysis`, `Jupyter`). Öğrenilen `Machine Learning` ve olumsuz `Apache Spark`'ı ayrı tutun (`Pandas` artık olumlu tespit edilmelidir). |
| **05** | `05_DevOps_TR.pdf` | TR | `DevOps Engineer` | `4` | 11 olumlu beceriyi onaylayın (`Linux`, `Bash`, `Docker`, `Kubernetes`, `Terraform`, `AWS`, `Git`, `GitHub Actions`, `CI/CD`, `Prometheus`, `Grafana`). Olumsuz `Microsoft Azure`'ı eklemeyin. |
| **06** | `06_Flutter_Junior_TR.pdf` | TR | `Flutter Developer` | `0` | 6 olumlu beceriyi onaylayın (`Flutter`, `Dart`, `Git`, `REST API`, `SQLite`, `Unit Testing`). Öğrenilen `Kotlin` ve olumsuz `Swift`'i ayırın; deneyim alanını açıkça `0` bırakın. |
| **07** | `07_Scanned_Backend_EN.pdf` | EN | — | — | Analiz başarısız olmalı (`NO_EXTRACTABLE_TEXT` ve `OCR_REQUIRED` uyarıları); önceki `06` sonucunun ekranda kalmadığını doğrulayın ve başarısız analiz tanılama arşivini indirin. |

Ek kurtarma kontrolü: 07. adımdan hemen sonra `01_Backend_EN.pdf` dosyasını yeniden yükleyip analizin normale döndüğünü doğrulayın. İstenirse aynı 01–06 dosyalarının `.docx` sürümleriyle beceri tespit sayılarının eşleştiğini de kontrol edin.

## 6. Soğuk ve Sıcak Önbellek Gözlemi

Her öneri isteğinden sonra **Son istek tanılama bilgileri / Latest request diagnostics** açılır bölümünü ve **Sistem durumu / System status** sayfasını inceleyin:

- **Soğuk yorumlama önbelleği (01. aday):** `Yorumlama önbelleği isabeti = 0`, `Önbellekte bulunmayan yorumlama = havuzdaki aktif uygun ilan sayısı` (ör. 224), `Gerçek ilan yorumlama çağrısı = 224`, daha yüksek `İlan yorumlama süresi`.
- **Sıcak yorumlama önbelleği (02–06. adaylar, aynı değişmemiş havuzda):** `Yorumlama önbelleği isabeti = 224` (veya tüm uygun ilanlar), `Önbellekte bulunmayan yorumlama = 0`, `Gerçek ilan yorumlama çağrısı = 0`, `İlan yorumlama süresi` birkaç milisaniyeye düşer.
- **Vektör önbelleği ayrımı:** `Vektör önbellek isabeti` / `hits` kalıcı SQLite embedding önbelleğini, `Yorumlama önbelleği isabeti` ise süreç içi yapılandırılmış gereksinim/rol/kıdem önbelleğini gösterir.

## 7. Arşiv Adlandırma ve Üzerine Yazmama Kuralı

Eski `CareerMatch_01_Backend_EN.zip` .. `CareerMatch_07_Scanned_PDF.zip` arşivlerini **kesinlikle üzerine yazmayın** (ayrı bir yeni klasöre veya aşağıdaki ön ek/son eklerle kaydedin). Tanılama ekranında **Özel rapor kimliği** alanına şu benzersiz kimlikleri girin ve her adayda ZIP dosyasını indirin (ekran görüntüsü almaya gerek yoktur; tüm metrikler, SHA-256 doğrulamaları, rol/kıdem/gereksinim/ödünleşim ve önbellek verileri ZIP içindedir):

- **Senaryo A (Kıdem filtresiz — Ana Karşılaştırma):**
  - `Final_v2_01_Backend_EN`
  - `Final_v2_02_Frontend_EN`
  - `Final_v2_03_ML_EN`
  - `Final_v2_04_Data_Analyst_TR`
  - `Final_v2_05_DevOps_TR`
  - `Final_v2_06_Flutter_Junior_TR`
  - `Final_v2_07_Scanned_PDF`
- **Senaryo B (İsteğe Bağlı Kıdem Filtreli Karşılaştırma — Ayrı Adlarla):**
  - Örneğin `02_Frontend_EN` için kıdem `Junior` seçili iken `Final_v2_02_Frontend_EN_SeniorityJunior`
  - Örneğin `06_Flutter_Junior_TR` için kıdem `Internship` + `Junior` seçili iken `Final_v2_06_Flutter_TR_SeniorityInternJunior`
  - Örneğin `01_Backend_EN` için `Junior` + `Mid` seçili iken `Final_v2_01_Backend_EN_SeniorityJuniorMid`

Kıdem filtreli (Senaryo B) arşivleri hiçbir zaman Senaryo A arşivleriyle aynı adla kaydetmeyin; filtre seçimini `preferences.json` içinde `seniority_levels` alanından ayırt edebilirsiniz.
