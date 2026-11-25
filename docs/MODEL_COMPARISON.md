# TF-IDF ve gerçek E5 karşılaştırması

Tarih: **24 Kasım 2026**. Bu belge gerçekten çalıştırılan yerel pretrained E5
çıktılarını ve yeniden üretilmiş TF-IDF baseline'ını karşılaştırır.
Sahte test backend'inin çıktıları kalite sonucu olarak kullanılmadı.

## Ortak protokol

Task 07'nin 24 eğitim belgesi, 10 aday vakası, ilanları ve relevance notları
değiştirilmedi. E5 frozen zero-shot kullanıldı; TF-IDF yalnızca orijinal training
corpus'unda fit edildi. K=3; MRR bütün sıralamadan; aday başına macro ortalama.

Binary relevance grade > 0, Precision paydası K, Recall paydası bütün ilgili işlerdir.
Graded NDCG gain=2^grade−1; ilgili iş yoksa metrikler 0'dır.
Metrik formülleri ve ortak evaluate_cases hattı yeniden kullanıldı.
Değerlendirme metinleri geliştirmede daha önce görüldüğü için bu küme ortak
geliştirme benchmark'ıdır; bağımsız/kör final test değildir. Task 15 için ayrı,
bağımsız etiketli final kümesi gereklidir.

Birleşik fixture SHA-256:
`dccfb0938485ca6424409841ba80c822015adb91b16b246307874f8f7eb48231`.

- training.json: `e4c6cb71a8499c87217948ff509d57bff306e6c090ff4357e6b34add7f3182c9`
- evaluation.json: `7b6b117f2b5bd1107f8fa69c144b49282d2596afccc87ffbc4df0eb9782f34a6`

## Ölçülen genel sonuçlar

| Metrik | TF-IDF | E5 Small | E5 − TF-IDF |
|---|---:|---:|---:|
| Precision@3 | 0.533333 | 0.533333 | 0.000000 |
| Recall@3 | 0.900000 | 0.900000 | 0.000000 |
| MRR | 0.733333 | 0.850000 | +0.116667 |
| NDCG@3 | 0.777522 | 0.863093 | +0.085571 |

10 vaka değerlendirildi; dışlanan veya geçersiz vaka yoktu.
Önceki Task 07 metrikleri yeniden üretildi. MRR/NDCG artışı bu küçük kümede
sıralamanın değişmesini gösterir; precision/recall artışı yoktur.
Koleksiyonlar çoğunlukla K kadar veya daha küçüktür; bu yüzden Precision/Recall
farklı sıralamaları sınırlı ölçüde ayırt eder.

## Dil çiftleri

Her hücre TF-IDF / E5 biçimindedir.

| Dil çifti | Vaka | Precision@3 | Recall@3 | MRR | NDCG@3 |
|---|---:|---:|---:|---:|---:|
| EN → EN | 6 | .5000 / .5000 | .8333 / .8333 | .7500 / .8333 | .7718 / .8333 |
| TR → TR | 2 | .6667 / .6667 | 1.0000 / 1.0000 | .7500 / 1.0000 | .8221 / 1.0000 |
| EN → TR | 1 | .3333 / .3333 | 1.0000 / 1.0000 | .3333 / .5000 | .5000 / .6309 |
| TR → EN | 1 | .6667 / .6667 | 1.0000 / 1.0000 | 1.0000 / 1.0000 | 1.0000 / 1.0000 |

Tek vakalı dil grupları istatistiksel üstünlük kanıtı değildir. Aynı yazarlı
sentetik etiketler ve küçük örnekler gerçek tavsiye kalitesini temsil etmez.

## Gerçek hata ve sıralama analizi

| Vaka | TF-IDF sırası | E5 sırası | Gözlem |
|---|---|---|---|
| turkish_backend | unrelated, strong, partial | strong, partial, unrelated | İlgili ilan 2 → 1 |
| cross_language_no_shared | a_distractor, b_unrelated, z_relevant | a_distractor, z_relevant, b_unrelated | İlgili ilan 3 → 2; hâlâ ilk değil |
| unseen_terms | a_unrelated, z_relevant | z_relevant, a_unrelated | OOV lexical eşitliğinden daha iyi sıra |
| missing_description | strong, unrelated | strong, unrelated | Başlık-only, iki yöntemde de ilk |
| multiple_relevant | devops, cloud, systems, unrelated | devops, cloud, systems, unrelated | İlk üç ilgili iş aynı |
| zero_overlap | first, second | second, first | İlgili iş yok; iki yöntemde bütün metrikler 0 |

english_backend, english_frontend, turkish_data ve
cross_language_shared_technology vakalarında da iki yöntem strong, partial,
unrelated sırasını üretti. NDCG açısından E5 üç vakada daha yüksek, yedisinde
eşittir. Bu çalıştırmada TF-IDF'nin daha yüksek NDCG verdiği vaka gözlenmedi;
bunun için yeni veya değiştirilmiş bir örnek uydurulmadı.

Türkçe backend vakasında lexical yöntemin genel kelimelere duyarlılığıyla tutarlı
bir hata düzelmiştir. Bu, E5'in hangi iç özelliği kullandığının kanıtı değildir.
Ortak sözcüksüz EN→TR örneğinde E5 ilgili ilana 0.81017, distractor'a 0.83789 ham
kosinüs verdi. Daha genel/anlamsal benzerlik, rolün gerçekten uygun olduğu
anlamına gelmez; her iki yöntem de burada top-1'i yanlış seçmiştir.
Distractor'ın ortak genel kavramları nedeniyle fazla benzer görünmesi olası bir
açıklamadır, doğrulanmış model içi açıklama değildir.

unseen_terms vakasındaki pseudoword'ler için doğru sıra, modelin yeni bir
teknolojiyi bildiğini kanıtlamaz; alt-kelime/yazım benzerliği katkıda bulunmuş olabilir.
missing_description vakasında title-only sonuç doğru sırada olsa da gereksinimler
bilinmez ve kalite uyarısı korunur. zero_overlap anlamsız aday metninde E5
0.775–0.778 civarı pozitif skorlar üretmiştir; buna rağmen hiçbir iş ilgili değildir.
Yüksek ham skor için işe uygunluk eşiği veya yüzde yorumu yapılmamalıdır.

## Model kimlikleri ve çalıştırma

E5 revision: `614241f622f53c4eeff9890bdc4f31cfecc418b3`.
E5 yöntem kimliği: `multilingual_e5_small_v1`.
E5 uygulama/config kimliği:
`7988d48c9846bce718a23f74d32272f558bc302fc701d2fab8e0d6b83e5244a5`.

TF-IDF model kimliği:
`16051c45f9c25ed8f900195b808411b2fde3e67f60c9a0c0ffcb542a2c0db821`.

Gerçek raporlar Git dışındadır:

- data/processed/tfidf_evaluation/task08_tfidf.json
- data/processed/embedding_evaluation/semantic.json
- data/processed/embedding_evaluation/comparison_verified.json

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_tfidf.py --output data/processed/tfidf_evaluation/task08_tfidf.json
.\.venv\Scripts\python.exe scripts/evaluate_embeddings.py
.\.venv\Scripts\python.exe scripts/compare_matching_models.py --tfidf data/processed/tfidf_evaluation/task08_tfidf.json --semantic data/processed/embedding_evaluation/semantic.json --output data/processed/embedding_evaluation/comparison_verified.json
```

Mevcut raporlar ezilmez; tekrar için yeni output adı seçilmelidir.
Karşılaştırıcı fingerprint, vaka/ilan kimlikleri, notlardan hesaplanan metrikler,
K/metric politikası, model/config ve TF-IDF training metadata'sını kontrol eder.
Uyumsuz veya kurcalanmış raporlar reddedilir. Ortak evaluate_cases tipi yalnızca
iki sonucun paylaştığı protokole genişletildi; TF-IDF hesapları değiştirilmedi.

## Performans yorumu ve Task 09

100 ve 1.000 ilan için gerçek CPU ölçümleri SEMANTIC_EMBEDDINGS.md içindedir.
Önceki TF-IDF 1.000-ilan medyanı 33.295 ms ile E5'in bu oturumdaki medyanını
farklı tekrar/önbellek/çalıştırma koşullarına rağmen doğrudan hız üstünlüğü kanıtı
olarak kullanmıyoruz. Model yükleme ve ilan embedding maliyeti ayrıca hesaba katılmalıdır.

Affine skor dönüşümü yöntemler arası kalibrasyon değildir. Task 09 ham lexical
ve semantic bileşenlerini ayrı korumalı; beceri/deneyim kanıtı ve hybrid ağırlıkları
uygun geliştirme verisiyle ele almalıdır. Bu görevde hybrid algoritma uygulanmadı.


## Task 09 — Gerçek E5 ile hibrit karşılaştırması

Aynı 10 aday ve 28 aday–ilan çifti üzerinde TF-IDF ve E5 sonuçları yeniden üretildi. Hibrit P@3 0,533333, R@3 0,900000, MRR 0,850000 ve NDCG@3 0,861377 aldı. E5'in NDCG@3 değeri 0,863093 idi. Türkçe backend vakasında hibrit güçlü ilanı ilk sırada tuttu, kısmen ilgili ilanı üçüncü sıraya indirdi.

Ayrı 24 adaylı geliştirme kümesinde hibrit ve E5 için NDCG@3 sırasıyla 0,824628 ve 0,820935 oldu. MRR aynı sırayla 0,885417 ve 0,916667 ölçüldü. Dokuz varyantın tüm sonuçları ve hatalı sıralanan ilanların bileşenleri [Task 09 değerlendirmesinde](HYBRID_EVALUATION.md) bulunur.
