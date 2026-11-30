# Bağımsız inceleyiciye teslim

**28 Kasım 2026.** Düzeltilmiş yürütücü ve ayrı deneysel manifest hazırlandı. Bağımsız etiketleme inceleyicinin sorumluluğundadır. Aşağıdaki örneklerin tamamı yapay zekâ tarafından hazırlanmış eğitim örnekleridir. Bağımsız veri kümesine, onun çevirilerine veya yeniden yazılmış örneklerine dahil edilmemelidir.

## Özel çalışma dizini

Depo kökünde PowerShell ile çalışın. Aşağıdaki kopyalama adımı **yeni** bir özel dizin içindir. Dizin varsa mevcut dosyaları korumak için durur.

```powershell
$privateSet = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'CareerMatchPrivate\review-v1'
if (Test-Path -LiteralPath $privateSet) { throw 'Bu özel dizin zaten var.' }
New-Item -ItemType Directory -Path $privateSet | Out-Null
foreach ($name in 'ranking.json','annotations.json','review.json') {
    Copy-Item -LiteralPath (Join-Path 'docs/holdout-template' $name) -Destination (Join-Path $privateSet $name)
}
```

```text
CareerMatchPrivate/
  review-v1/
    ranking.json
    annotations.json
    review.json
```

Taslak, kişi bazlı ilk değerlendirmeler ve uzlaşma gerekçeleri ayrı ve özel tutulur. Değerlendirme girdileri UTF-8 JSON olmalıdır. Kişisel özgeçmiş, gerçek sağlayıcı ilanı veya gerçek iletişim bilgisi kullanmayın.

## ranking.json

| Konum | Alanlar ve anlamları |
|---|---|
| Kök | `version` boş olmayan veri sürümü, `split` tam olarak `"holdout"`, `provenance` gerçek yazım ve etiketleme geçmişi. `jobs` ve `candidates` dizilerinin her birinde 1–200 kayıt. |
| Her iki kayıt türü | `id` kalıcı kimlik, `family` kaynak ailesi (her ikisi 1–100 karakter). `text` özgün mesleki metin (1–100.000 karakter), `language` yalnızca `"en"` veya `"tr"`. |
| Her ilan | Ortak alanlara ek olarak `title` boş olmayan ilan başlığı. İlan metni aynı uygun havuzdaki bütün adaylar için sabittir. |
| Her aday | Ortak alanlara ek olarak `role` çözümlenebilir rol tercihi, tercihen katalog kimliği. `years` açıkça bildirilen, negatif olmayan sayısal deneyim veya `null`. `grades` her ilan kimliğini tek bir **tamsayı** puana eşleyen nesne. |

Puan 0 açık uyumsuzluk veya ilgisizlik, 1 zayıf/komşu uygunluk, 2 anlamlı uygunluk, 3 merkezî gereksinimlere güçlü kanıt demektir. Eşik ≥2, NDCG dört seviyeyi kullanır. Tercih edilen bir becerinin eksikliği tek başına zorunlu bir uyuşmazlık oluşturmaz. Eksik, fazla, yinelenen anahtar ve `true` gibi puanlar geçersizdir. Her aday tüm ilanlar için değerlendirilir. Şema fazladan sıralama alanlarını reddeder. Belirsiz bir yıl değerini `null` bırakın. Senaryo metnini açıkça okuyarak değerlendirin.

## annotations.json

Kök alanları `split: "holdout"`, `requirements`, `roles`, `experience`. Her dizi 1–2.000 kayıt içerir. Üçündeki her kayıtta benzersiz `id`, kaynak ailesini belirten `family` ve orijinal `text` bulunur. Çeviri, yeniden ifade ve ad değişiklikleri kaynak aile kimliğini paylaşır. Geliştirme ailelerini bağımsız kümeye taşımayın. Ayrı bağımsız işler veya adaylar için ayrı kimlikler kullanın. Metin, aile ve kimlik çakışmaları kontrol edilir. Yakınlık denetimi normalleştirilmiş metinlerde SequenceMatcher ≥0,85 kullanır. İki dil arasındaki anlamsal benzerliği inceleyicinin de kontrol etmesi gerekir.

| Kayıt | Alan ve kurallar |
|---|---|
| Gereksinim pasajı | Ortak alanlar, `language` (en/tr) ve `groups` dizisi. Gerçekten etiketlenecek teknoloji yoksa boş dizi kullanılabilir. |
| Grup | `category` değerleri `required` (zorunlu), `preferred` (tercih), `not_required` (açıkça gerekmiyor), `learning` (öğrenme), `unclassified` (örn. görev/şirket bağlamı), `uncertain` (belirsiz). `mentions` en az bir öğe içerir. Gerçek alternatifleri bir grupta, birlikte gereken becerileri ayrı gruplarda tutun. |
| Her beceri ifadesi | `skill` kanonik beceri adı, `start` ve `end` tamsayı. Python Unicode kod noktalarıyla sıfır tabanlı **[start, end)** aralığı. Girilen orijinal metinde `text[start:end]` doğru ifadeyi göstermelidir. UTF-8 baytı veya UTF-16 kod birimi saymayın. Önceden kırpma, küçük harfe çevirme veya satır sonunu değiştirme ofsetleri bozabilir. |
| Her unvan | Ortak alanlar, `primary` kanonik rol kimliği veya `null`, `secondary` kabul edilebilir ikincil rol kimlikleri dizisi, `seniority` metindeki kıdem veya `null`, `specialization` uzmanlık veya `null`. Mevcut metrikler birincil rol ve bilinmeyenlerde çekimserliği değerlendirir. İkincil rolü, kıdemi ve uzmanlığı bağımsız doğruluk puanına katmaz. |
| Her deneyim ifadesi | Ortak alanlar, `kind` alanında `general`, `preferred`, `specific`, `alternative` veya `unknown`. `minimum`, `maximum` sayısal yıl veya `null`. Sınırlar 0–99 ve `maximum ≥ minimum`. Bilinmeyende iki sınır da `null`. Diğer türlerde alt sınır gerekir, üst sınır yalnızca belirtilmişse doldurulur. |

**Hariç tutulan kısa örnek.** `🧭 Decode the quay ledger with SQL.` metninde `text[30:33]` tam olarak `SQL` verir. Bu örnek ofset saymayı gösterir. Bir görev cümlesindeki teknoloji adı, tek başına zorunlu yeterlilik etiketi için gerekçe değildir. Örnek bir tercih cümlesi `Tercihen SQL` için grup şöyle yazılabilir.

```json
{"category":"preferred","mentions":[{"skill":"SQL","start":9,"end":12}]}
```

## review.json

| Alan | İnceleyicinin kaydedeceği bilgi |
|---|---|
| `manifest_sha256` | Kabul edilen manifest için `verify` çıktısındaki tam 64 onaltılık karakter. Bu sürüm için beklenen özet `cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38`. Aşağıdaki komutla karşılaştırıp aynı değeri girin. |
| `independent` | Veri yazımı ve etiketleme uygulama/ayar seçiminden bağımsız yapıldıysa gerçek JSON boolean `true`. |
| `blind_to_predictions` | Etiketler model tahminleri görülmeden verildiyse `true`. |
| `families_reviewed` | Kaynak aileleri, önceki örnekler ve iki dilde çakışmalar kontrol edildiyse `true`. |
| `adjudicated` | Belirsiz kararlar belirtilen prosedürle karara bağlandıysa `true`. |
| `reviewer_protocol` | Kim yazdı, süreç nasıl bağımsız kaldı, belirsiz kararlar nasıl çözüldü, varsa hangi yapay zekâ desteği kullanıldı? Boş olmayan gerçek bir süreç açıklaması yazın. |
| `agreement` | İki bağımsız etiketleme varsa uzlaşma öncesi yöntem, sayı ve sonuç. Yoksa `"unmeasured"`. Ölçüldüyse nesne alanları: boş olmayan `method`, [−1,1] aralığında sayısal `value`, pozitif tamsayı `judgments` ve en az 2 olan tamsayı `annotators`. Ön kontrol beyanın biçimini denetler. İnsanların gerçekten bağımsız çalıştığına dair kanıt inceleyicide kalır. |

## Önerilen iş yükü ve kontrol

1. Birbirinden bağımsız ailelerden 6 İngilizce ve 6 Türkçe aday, her dilde 10 ilan hazırlayın. Ortak havuz için **240** yargı gerekir. Yaklaşık **40 pasaj, 30 unvan ve 25 deneyim örneği** hazırlayın. Bunlar hedeftir. Kaynaklar izin verirse aile sayısını artırın.
2. Açık, olumsuz, tercih edilen, alternatif, görev ve bilinmeyen örnekler ekleyin. Sınırdaki puanların gerekçelerini özel olarak kaydedin. Geliştirme etiketlerini kopyalamayın.
3. Her puanı ve her kaynak dilimini ikinci kez okuyun. Tüm birincil ve ikincil rol kimliklerini ve kanonik becerileri kontrol edin. Gerçek bağımsız insan yazımı ile yapay zekâ destekli taslakların kökenini ayrı kaydedin. İnceleyicinin bağımsızlık beyanını proje sahibi denetler.
4. Etiketlemeyi bitirip dosyaları kilitleyin. İkinci bağımsız kişi gerçekten görev aldıysa ilk yargılar üzerinden uyumu ölçün, ardından anlaşmazlıkları çözün. Aynı aileden varyantları ayrı bağımsız gözlem saymayın.

## Puanlama yapmadan doğrulama

Pasajları etiketlemeden önce NFC ve LF kullanın, baştaki ve sondaki boşluğu temizleyin. Birden fazla anlama sahip katalog adı için kaynağın gerçekten o beceriyi ifade ettiğini inceleyici belirler. Komut kanonik adı, takma adı, büyük/küçük harf politikasını ve kaynak dilimini denetler. Teknik bağlamın doğruluğu ve iki dilde anlamca eşdeğer aileler insan incelemesi gerektirir.

Depo kökünde, yukarıda oluşturduğunuz özel dizini kullanın. Teknik karşılaştırma dosyası `artifacts/model-evaluation/development-15b1.json` da bu sürümle birlikte bulunmalıdır. Ön kontrol E5 yüklemeden üç özel dosyanın bayt özetlerini, aday, ilan, yargı ve anotasyon sayılarını verir. Geçersiz girdi komutu hata koduyla bitirir.

```powershell
$privateSet = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'CareerMatchPrivate\review-v1'
$manifest = 'configs/quality_freeze_15b1.json'
.\.venv\Scripts\python.exe -B scripts/evaluate_model_quality.py verify --manifest $manifest
if ($LASTEXITCODE -ne 0) { throw 'Manifest doğrulanamadı.' }
.\.venv\Scripts\python.exe -B scripts/evaluate_model_quality.py validate-holdout --manifest $manifest --directory $privateSet
if ($LASTEXITCODE -ne 0) { throw 'Özel girdiler doğrulanamadı.' }
```

## İleride yapılacak bağımsız puanlama

Özel girdileri ve manifesti kilitleyip özetleri kaydedin. Bağımsız inceleme ve ön kontrol tamamlandığında, aynı dizin ve manifest için bir kez çalıştırın.

```powershell
.\.venv\Scripts\python.exe -B scripts/evaluate_model_quality.py holdout --manifest $manifest --directory $privateSet
```

Hedef `artifacts/model-evaluation/holdout.json` dosyasıdır. NTFS üzerinde aynı dizindeki tamamlanmış geçici dosyaya sabit bağlantı kurularak yayımlanır. Hedef varsa içeriğini ayrıca inceleyin. Başarılı ön kontrol ve dosyanın varlığı tek başına bağımsız deneyin tamamlandığını kanıtlamaz.
