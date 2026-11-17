# Veri seti lisans ve gizlilik incelemesi

Doğrulama tarihi: **17 Kasım 2026**. Karar: **UNRESOLVED / çözümlenmemiş**.
Amaç: yalnızca yerel eğitim deneyi. Tam CSV indirme ve işleme yapılmadı.

## İncelenen kanıtlar

| Kaynak | Gözlem |
|---|---|
| [Dataset kartı ve README](https://huggingface.co/datasets/nonameee12233/job-resume-matching/blob/main/README.md) | YAML metadata `license: mit`; lisans bölümünde “Please update the dataset license before publishing.” yer tutucusu |
| [Dosya ağacı](https://huggingface.co/datasets/nonameee12233/job-resume-matching/tree/main) | README, gitattributes ve üç CSV görünür; ayrı LICENSE dosyası listelenmiyor |
| [Dataset görünümü](https://huggingface.co/datasets/nonameee12233/job-resume-matching) | Görüntüleyici farklı CSV şemalarını birleştirirken hata veriyor |
| [Topluluk sayfası](https://huggingface.co/datasets/nonameee12233/job-resume-matching/discussions) | İncelenen açık görünümde izin açıklayan bir tartışma bulunmadı |

Görünen kısa sürüm `6186dde`; görüntüleyici hata izindeki tam referans
`6186dded39f983b96a1a2eb4d1ecf365a90a46f9`.
Bu, uzaktaki sayfalardan gözlenen referanstır; indirilen CSV sürümü veya
yerel checksum doğrulaması değildir. Ham Hub API yanıtı bu oturumda okunamadı.

README araştırma amaçlarını anlatıyor; özgün veri kaynakları, onların lisansları,
izin zinciri, CV rızası ve gerçek/sentetik/anonimleştirilmiş ayrımı açıklanmıyor.
Embedding modelinin kimliği de belirtilmiyor. Araştırma niyeti bir izin kanıtı sayılmadı.

## İzin değerlendirmesi

| Kullanım | Sonuç |
|---|---|
| Yerel eğitim / araştırma | Mevcut kanıtla onaylanamadı |
| Yeniden dağıtım / halka açık veri paylaşımı | İzin doğrulanamadı; yapılmayacak |
| Ticari kullanım | İzin ve kaynak kapsamı doğrulanamadı |
| Öğrenilmiş ağırlık veya kişisel bilgi içeren çıktı paylaşımı | Ayrı kaynak ve gizlilik incelemesi gerekli |

MIT etiketi ile gövde arasındaki tutarsızlık çözülmeden sınırsız kullanım sonucu
çıkarılmamalıdır. Depoyu görüntüleyebilmek veri sahiplerinin iznini kanıtlamaz.
Bu inceleme hiçbir kullanım iznini doğrulanmış olarak işaretlemez.

## Gizlilik

CV alanları serbest metindir; ad, iletişim, adres, eğitim ve çalışma geçmişi
barındırabilir. Kimliklerin `candidate_id` şeklinde olması anonimlik garantisi
değildir. `source_row` da kaynak kayıtla bağlantı kurulmasına yardım edebilir.
Gerçek kişisel veri taraması yapılmadı; PII varlığı/yokluğu ve rıza durumu bilinmiyor.

Uygulanan araç yalnızca e-posta/telefon benzeri dizgiler için toplu sayaç üretir.
İsim, adres, dolaylı tanımlayıcı ve rıza tespiti yapmaz; bu sayaçlar anonimleştirme
kanıtı değildir. Vektörler de otomatik olarak kişisel veriden arınmış sayılmaz.

## Karar ve yeniden inceleme şartları

Şimdilik yerel eğitim deneyi için **sentetik fixture kullanılması** önerilir.
Tam indirme yapılmadı. Sağlayıcıya mesaj gönderilmedi veya konu açılmadı.

İzin verilebilmesi için kaynakların ve lisanslarının belgelendirilmesi, README
tutarsızlığının giderilmesi, amaç ve paylaşım kapsamının netleştirilmesi, rıza/
anonimleştirme incelemesinin tamamlanması gerekir. Kanıtlar sürümle eşleştirilmelidir.

`configs/dataset_access_review.json` bu nedenle `unresolved` durumundadır.
İndirme CLI'si bu dosya çözülmeden, tam commit SHA ve iki olumlu inceleme kararı
olmadan ağ çağrısı yapmaz. `--overwrite` bu kapıyı geçersiz kılmaz.
Sentetik testlerdeki onay belgeleri sadece yapay test senaryolarıdır.
