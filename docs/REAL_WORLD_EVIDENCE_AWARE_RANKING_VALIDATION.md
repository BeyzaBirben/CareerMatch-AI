# 17-G · Kanıt duyarlı sıralama ve öneri kalitesi doğrulaması

15 Aralık 2026 · `feature/evidence-aware-ranking` · Başlangıç `c72d558`

## RW06 ve başlangıç durumu

Önceki altı kurgusal adayın gerçek ilan tanılama raporlarında 60 önerinin 40’ı yalnızca metinsel getirim kanıtına, 19’u değerlendirilebilir beceri şartlarına dayanıyordu ve altı birinci önerinin beşi yalnızca metin benzerliğiyle üst sıraya yerleşmişti. Görev 17-D, 17-E ve 17-F yapılandırılmış beceri, rol, kıdem ve deneyim kanıtını iyileştirdikten sonra dahi eksik bileşen normalleştirmesi kaynaklı sıra etkisi devam etti: 17-F sentetik karşılaştırmasında Türkçe Veri Analisti için değerlendirilebilir beceri veya deneyim şartı bulunmayan `jobicy:15` (`0,55` kullanılabilir ağırlık) `0,916667` getirim ve `1,0` rol ile `0,924242` göreli puan alarak değerlendirilebilir gereksinimleri bulunan ilanların üstünde 1. sırada yer aldı.

## Mevcut normalleştirme matematiği ve yeniden üretilen vakalar

Üretim `legacy` profilinde nominal ağırlıklar getirim `0,50`, beceriler `0,35`, deneyim `0,10` ve rol `0,05` olarak tanımlıdır; Weighted RRF kanalları sözcüksel `0,40`, anlamsal `0,60` ve `k = 10` kullanır. Mevcut bileşen kümesi $A$ ve kullanılabilir ağırlık $w_{\text{avail}} = \sum_{c \in A} w_c$ olmak üzere etkin ağırlık $w_c^{\text{eff}} = w_c / w_{\text{avail}}$ ve göreli sıralama puanı $S_{\text{legacy}} = \sum_{c \in A} w_c^{\text{eff}} s_c$ olarak hesaplanır. `available_weight` bileşen kapsamını ölçer; istatistiksel güven veya işe uygunluk olasılığı değildir.

| Bileşen bileşimi | Getirim | Beceriler | Deneyim | Rol | Kullanılabilir ağırlık | Etkin getirim ağırlığı | Legacy puanı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Yalnızca getirim | 0,800000 | — | — | — | 0,50 | 1,000000 | 0,800000 |
| Getirim + rol | 0,916667 | — | — | 1,00 | 0,55 | 0,909091 | 0,924242 |
| Getirim + beceriler | 0,800000 | 0,60 | — | — | 0,85 | 0,588235 | 0,717647 |
| Getirim + deneyim | 0,800000 | — | 0,50 | — | 0,60 | 0,833333 | 0,750000 |
| Tüm dört bileşen | 0,800000 | 0,60 | 0,50 | 1,00 | 1,00 | 0,500000 | 0,710000 |
| Açık sıfır deneyimli getirim + rol + deneyim | 0,800000 | — | 1,00 | 1,00 | 0,65 | 0,769231 | 0,846154 |
| Kanıtsız zorunlu beceri (sıfır beceri) | 0,800000 | 0,00 | — | 1,00 | 0,90 | 0,555556 | 0,500000 |
| Açık sıfır genel deneyim (4 bileşen) | 0,900000 | 1,00 | 1,00 | 1,00 | 1,00 | 0,500000 | 0,950000 |
| Yalnız tercih edilen beceri | 0,800000 | 0,50 | — | — | 0,85 | 0,588235 | 0,676471 |
| Değerlendirilemeyen teknoloji deneyimi | 0,900000 | 1,00 | — | 1,00 | 0,90 | 0,555556 | 0,944444 |

Eksik deneyim ve beceri şartı kapsamı daraltırken puanı düşürmez; buna karşılık zorunlu beceri kanıtının olmaması (`skills = 0,0`) veya düşük deneyim (`experience < 1,0`) bileşeni mevcut tutarak göreli puanı aşağı çeker.

## Kanıt taksonomisi

[evidence_policy.py](../src/careermatch/matching/hybrid/evidence_policy.py) içinde tanımlanan `QualificationEvidence` her öneri için beş düzeyden birini (`structured_qualification_evidence`, `limited_qualification_evidence`, `text_and_role_only`, `retrieval_only`, `unscorable`) atar ve sinyalleri dört ayrı listede ayırır:

- **Olumlu sinyaller (`positive_signals`):** `TEXTUAL_RETRIEVAL_AVAILABLE`, `CANONICAL_ROLE_MATCH`, `MANDATORY_SKILLS_SUPPORTED`, `PREFERRED_SKILLS_SUPPORTED`, `EXPERIENCE_MINIMUM_MET`, `EXPLICIT_ZERO_EXPERIENCE_MET`.
- **Bilinen olumsuz sinyaller (`negative_signals`):** `CANONICAL_ROLE_DIFFERENT`, `EXPLICIT_CANDIDATE_CONTRADICTION`, `EXPERIENCE_SHORTFALL` (eksik CV kanıtı asla `negative_signals` içine yazılmaz).
- **Profilde desteklenmeyen şart sinyalleri (`unsupported_signals`):** `MANDATORY_SKILLS_UNSUPPORTED`, `PREFERRED_SKILLS_UNSUPPORTED`.
- **Değerlendirilemeyen ve belirsiz sinyaller (`unassessable_signals`):** `NO_ASSESSABLE_SKILL_REQUIREMENTS`, `PREFERRED_ONLY_SKILL_REQUIREMENTS`, `NO_GENERAL_EXPERIENCE_REQUIREMENT`, `EXPLICIT_NO_EXPERIENCE_REQUIRED`, `TECHNOLOGY_TENURE_UNASSESSABLE`, `UNKNOWN_OR_CONTRADICTORY_REQUIREMENTS`, `MISSING_CANDIDATE_SKILL_EVIDENCE`, `MISSING_CANDIDATE_EXPERIENCE`, `UNKNOWN_ROLE_COMPARISON`, `SENIORITY_UNKNOWN`, `SENIORITY_CONFLICTING`.

Bu ayrım sayesinde `retrieval_only` ve `text_and_role_only` öneriler olumsuz yeterlilik olarak etiketlenmez; yüksek `available_weight` değeri tek başına olumlu uyum anlamına gelmez ve küçük `available_weight` adayın yetersizliğini kanıtlamaz.

## Karşılaştırılan sıralama politikaları

Tüm alternatif politikalar özgün `final_score` / `relative_score` değerini ve nominal/etkin ağırlıkları değiştirmez; sıralama davranışını ayrı `ordering_score`, `legacy_rank`, `ordering_policy`, `ordering_policy_version`, `ordering_policy_parameters` ve `ordering_reasons` alanlarıyla kaydeder:

- **`legacy` (`legacy_v1`, `{}`):** Mevcut `S_legacy` sıralaması; eşitliklerde kimliğe göre artan deterministik sıralama.
- **`coverage_adjusted` (`coverage_adjusted_v1`, `alpha = 0,25`):** `S_cov = S_legacy * (available_weight ** alpha)`. Kısa/eksik açıklamalı ilanların puanını kapsam üssüyle indirger.
- **`evidence_aware` (`evidence_aware_v1`, `prior = 0,50`, `shrinkage = 0,30`):** Eksik ağırlık `m = 1 - available_weight` ve `p_eff = min(prior, S_legacy)` olmak üzere `S_shrink = (available_weight * S_legacy + shrinkage * m * p_eff) / (available_weight + shrinkage * m)`. Eksik kanıtı yalnızca muhafazakâr bir ön değere doğru çeker.
- **`evidence_grouped` (`evidence_grouped_v1`, `positive_threshold = 0,50`):** Sayısal puanı (`S_legacy`) korur; değerlendirilebilir ve en az bir gereksinimi olumlu desteklenen (`S_legacy >= 0,50`) ilanları 0. banda, kanıtı yetersiz/kısmi (`retrieval_only`, `text_and_role_only`) ilanları 1. banda ve değerlendirilebilir olduğu halde olumlu kanıt bulunmayan (`insufficient_positive_evidence`) ilanları 2. banda yerleştirir.

## Geliştirme ve karşılaştırma veri kümeleri

- **Geliştirme seti ([evidence_policy_dev.json](../tests/fixtures/ranking/evidence_policy_dev.json)):** 4 sentetik aday (2 İngilizce, 2 Türkçe) × 12 iki dilli ilan (48 aday-ilan çifti). Parametre duyarlılığı (`alpha` ∈ {0,15, 0,25, 0,50}, `shrinkage` ∈ {0,25, 0,30, 0,50}, `positive_threshold` ∈ {0,00, 0,50}) yalnızca bu set üzerinde incelendi.
- **Dondurulmuş karşılaştırma seti ([evidence_policy_comparison.json](../tests/fixtures/ranking/evidence_policy_comparison.json)):** 6 bağımsız sentetik aday (3 İngilizce, 3 Türkçe) × 14 iki dilli ilan (84 aday-ilan çifti). Metinler ve dereceler (`0`: ilgisiz/uyumsuz, `1`: zayıf ilişki, `2`: anlamlı uyum/makul uygunluk, `3`: güçlü destekli uyum) politika çalıştırmalarından önce donduruldu ve karşılaştırma sonrasında parametre ayarı yapılmadı.
- **Yazarlık ve sınırlamalar:** Her iki setin metinleri ve dereceleri yapay zekâ destekli mühendislik fikstürleridir; bağımsız insan değerlendirmesi içermez ve küçük sentetik örneklem büyüklüğü nedeniyle dar istatistiksel genelleme taşır.

## Karşılaştırmalı sıralama metrikleri

### Geliştirme seti (Yerel E5 · 4 aday × 12 ilan)

| Politika | NDCG@5 | NDCG@10 | P@5 | R@10 | MRR | EN NDCG@5 | TR NDCG@5 | Sıra değişimi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `legacy` | 0,9673 | 0,9901 | 0,6000 | 1,0000 | 1,0000 | 0,9557 | 0,9789 | 0 |
| `coverage_adjusted` (`0,15`) | 0,9817 | 0,9897 | 0,6000 | 1,0000 | 1,0000 | 0,9878 | 0,9755 | 9 |
| `coverage_adjusted` (`0,25`) | 0,9699 | 0,9928 | 0,6000 | 1,0000 | 1,0000 | 0,9643 | 0,9755 | 13 |
| `coverage_adjusted` (`0,50`) | 0,9603 | 0,9835 | 0,6000 | 1,0000 | 1,0000 | 0,9643 | 0,9563 | 22 |
| `evidence_aware` (`0,30`) | 0,9833 | 0,9913 | 0,6000 | 1,0000 | 1,0000 | 0,9878 | 0,9789 | 2 |
| `evidence_grouped` (`0,50`) | 0,9548 | 0,9777 | 0,6000 | 1,0000 | 1,0000 | 0,9643 | 0,9452 | 22 |

### Dondurulmuş karşılaştırma seti (Yerel E5 · 6 aday × 14 ilan)

| Politika | NDCG@5 | NDCG@10 | P@5 | P@10 | R@10 | MRR | EN NDCG@5 | TR NDCG@5 | Düşük bilgi ilgili (Top-5) | Yüksek bilgi ilgisiz (Top-5) | Eksik deneyim (Top-5) | Sıra değişimi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `legacy` | 0,981949 | 0,987893 | 0,700000 | 0,500000 | 1,000000 | 1,000000 | 0,979835 | 0,984063 | 2 | 1 | 4 | 0 |
| `coverage_adjusted` (`0,25`) | 0,978020 | 0,984427 | 0,700000 | 0,500000 | 1,000000 | 1,000000 | 0,964589 | 0,991451 | 2 | 1 | 5 | 26 |
| `evidence_aware` (`0,30`) | 0,978056 | 0,984321 | 0,700000 | 0,500000 | 1,000000 | 1,000000 | 0,972048 | 0,984063 | 2 | 1 | 4 | 5 |
| `evidence_grouped` (`0,50`) | 0,980500 | 0,981745 | 0,733333 | 0,500000 | 1,000000 | 1,000000 | 0,985485 | 0,975515 | 2 | 0 | 4 | 44 |

### Dondurulmuş karşılaştırma seti (Sentetik test kodlayıcı · 6 aday × 14 ilan)

| Politika | NDCG@5 | NDCG@10 | P@5 | R@10 | MRR | EN NDCG@5 | TR NDCG@5 | Sıra değişimi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `legacy` | 0,939594 | 0,949102 | 0,700000 | 1,000000 | 1,000000 | 0,892263 | 0,986925 | 0 |
| `coverage_adjusted` (`0,25`) | 0,948827 | 0,957327 | 0,700000 | 1,000000 | 1,000000 | 0,906204 | 0,991451 | 13 |
| `evidence_aware` (`0,30`) | 0,947380 | 0,956247 | 0,700000 | 1,000000 | 1,000000 | 0,907836 | 0,986925 | 2 |
| `evidence_grouped` (`0,50`) | 0,936075 | 0,950695 | 0,733333 | 1,000000 | 1,000000 | 0,896634 | 0,975515 | 55 |

Tüm politikalarda ters çevrilmiş ilan sırasıyla deterministik eşitlik kararlılığı (`deterministic_tie_order = True`) ve ilk sırada yeterlilik kanıtı olmayan ilan sayısının `0` olduğu doğrulandı (`no_qualification_in_top1 = 0`).

### Aday bazında karşılaştırma (Yerel E5)

- `cmp-en-backend`: `legacy` NDCG@5 `0,9876` (2. `cmp-1` derece 2, 3. `cmp-5` derece 1) → `coverage_adjusted` ve `evidence_aware` `0,9643` (`cmp-5` deneyim açığı olan ilanı `cmp-1` düşük bilgili ilgili ilanın üstüne çıkardı); `evidence_grouped` `0,9565`.
- `cmp-en-frontend-jr`: tüm politikalarda NDCG@5 `1,0000` (1. `cmp-6` derece 3).
- `cmp-en-ml-unk`: `legacy` ve `evidence_aware` `0,9519` (`cmp-9` 1., `cmp-7` ilgisiz yüksek bilgili ilan 4.); `coverage_adjusted` `cmp-7`’yi 2. sıraya taşıyarak NDCG@5’i `0,9295`’e düşürdü; `evidence_grouped` `cmp-7`’yi 2. banda iterek NDCG@5’i `1,0000` ve P@5’i `1,0000` yaptı.
- `cmp-tr-data`: `legacy`, `coverage_adjusted` ve `evidence_aware` `1,0000` (1. `cmp-11` derece 3, 2. `cmp-10` derece 2); `evidence_grouped` `cmp-10`’u 5. sıraya iterek `0,9522`’ye düşürdü.
- `cmp-tr-mobile-0`: tüm politikalarda `1,0000` (1. `cmp-12` derece 3).
- `cmp-tr-backend-4`: `legacy` ve `evidence_aware` `0,9522`; `coverage_adjusted` ve `evidence_grouped` `cmp-14`’ü aşağı iterek `0,9744`’e çıkardı.

## Seçilen politika ve üretim varsayılanı kararı

**Üretim varsayılanı olarak `legacy` korunur.** Görev 17-D/E/F çıkarım iyileştirmelerinden sonra gerçek yerel E5 ile dondurulmuş karşılaştırma setinde en yüksek genel NDCG@5 (`0,981949`) ve NDCG@10 (`0,987893`) değerlerini `legacy` sağladı. Sayısal düzeltme ve bantlama politikalarının her biri ölçülebilir bir ödünleşim üretti: `coverage_adjusted` yüksek kapsamlı ancak uyumsuz/deneyim eksikli ilanları (`cmp-5`, `cmp-7`) düşük bilgili ilgili ilanların (`cmp-1`) önüne geçirebildi; `evidence_aware` (`0,30`) daha ölçülü davransa da `cmp-1`/`cmp-5` sırasını bozdu; `evidence_grouped` ilgisiz yüksek bilgili `cmp-7` ilanını Top-5’ten çıkarsa da gerçekçi kısa Türkçe ilan `cmp-10`’u geriye itti. Bu nedenle tüm önerilerde `QualificationEvidence` sınıflandırması ve açıklamaları zenginleştirilip üç yeni politika yalnızca isteğe bağlı deneysel seçenek olarak sunuldu; üretim varsayılanı değişikliği Görev 17-I gerçek ilan karşılaştırmasına bırakıldı.

## Arayüz ve tanılama dışa aktarma değişiklikleri

- Sekiz Streamlit sayfasının tamamı korundu ([app.py](../src/careermatch/ui/app.py), [results.py](../src/careermatch/ui/results.py), [i18n.py](../src/careermatch/ui/i18n.py)).
- **İş tercihleri** sayfasına varsayılanı `Legacy (default)` olan `ordering_policy` seçimi eklendi; değişiklik önceki sonucu geçersiz kılar, oturum içinde izole kalır ve otomatik yeniden sıralama ya da sağlayıcı eşitlemesi başlatmaz.
- Eşleşme kartları `QualificationEvidence.tier` düzeyini, deneyim açığı / değerlendirilemeyen deneyim / desteklenmeyen zorunlu beceri uyarılarını ve deneysel politika seçiliyken ayrı `ordering_score` + `legacy_rank` bilgisini özgün `relative_score` yanında gösterir.
- Tanılama şeması `1.0` ([diagnostics.py](../src/careermatch/ui/diagnostics.py), [archive.py](../src/careermatch/ui/archive.py)) `manifest.json`, `preferences.json`, `diagnostics.json`, `recommendations.json` ve `recommendations.csv` dosyalarına eklemeli `ordering_policy*`, `ordering_score`, `legacy_rank`, `ordering_reasons`, `qualification_evidence` (`unsupported_signals` dahil) ve `seconds.ordering_policy` alanlarını ekler; indirme sırasında yeniden yorumlama, sıralama, çıkarım veya sağlayıcı isteği yapmaz.

## Yerel E5 duman testi

Beş sentetik aday (`en_backend_2y`, `en_frontend_jr_1y`, `en_ml_unk`, `tr_data_3y`, `tr_mobile_0y`), 14 sentetik ilan, geçici SQLite veritabanı ve onaylı yerel `local_e5` (`614241f622f53c4eeff9890bdc4f31cfecc418b3`, anlamsal kimlik `d25f6fda7060d1f1be322ba170727d0543e1df802ffb865f1348e5e774c17953`, TF-IDF `16051c45...`) ile 4 politikanın tamamı çalıştırıldı. Tüm koşullarda aday beceri çıkarımı ve `relative_score` bire bir aynı kaldı, sağlayıcı senkronizasyon denemesi `0` oldu ve üretilen 20 tanılama ZIP arşivinin SHA-256 doğrulamaları geçti.

## Yalıtılmış politika performans gözlemleri

Önceden hesaplanmış 224 sentetik öneri üzerinde (`order_entries`, 50 tekrar, E5 başlatma/vektörleme/gereksinim yorumu ve DB erişiminden yalıtılmış) medyan süreler:

- `legacy`: `0,7933 ms` (min `0,5235`, max `1,4536`)
- `coverage_adjusted` (`0,25`): `1,0027 ms` (min `0,7943`, max `2,1559`)
- `evidence_aware` (`0,30`): `1,1213 ms` (min `0,9578`, max `2,8886`)
- `evidence_grouped` (`0,50`): `0,9722 ms` (min `0,7766`, max `2,3544`)

## Regresyon ve tarihsel bütünlük

| Kontrol | Önce | Sonra | Süre / Not |
| --- | --- | --- | --- |
| Hedefli birleştirme öncesi düzeltme paketi (`run_offline_tests`) | — | 90 / 90 geçti | 25,43 s, dış ağ olayı 0 |
| Tam çevrimdışı test toplama (`run_offline_tests`) | 1.606 | 1.629 test toplandı | 4,03 s, dış ağ olayı 0 |
| Tam çevrimdışı regresyon paketi (`run_offline_tests`) | 1.606 | 1.629 / 1.629 geçti | 94,18 s, 0 hata / 0 atlama / 0 ağ olayı |
| `ruff check .`, `pip check`, `git diff --check` | — | Çıkış 0 | Eklenen Python yorum belirteci 0 |
| Tarihsel `evaluate_model_quality.py verify-original` | 0 | 0 | Korunan tarihsel ortam |
| Tarihsel `evaluate_model_quality.py verify --manifest ...15b1.json` | 0 | 0 | `experimental-1.2.0` |
| Tarihsel `evaluate_exploratory.py verify` | 0 | 0 | Korunan tarihsel ortam |
| Tarihsel `verify_restored.py` | 0 | 0 | Taşınmış girdi denetimi |

## RW06 kararı ve kalan sınırlar

RW06, kanıt taksonomisi (`QualificationEvidence`), arayüz/tanılama şeffaflığı ve denetlenmiş isteğe bağlı sıralama politikası çerçevesi için kapatılabilir. Gerçek dünya sıralama kalitesi kabul karşılaştırması Görev 17-I kapsamında kalır; gereksinim yorumu önbelleklemesi Görev 17-H’dedir. Küçük sentetik örneklem büyüklüğü, insan yargısı eksikliği ve gerçek ilan dağılımının yalnızca 17-I’da doğrulanacak olması temel sınırlamalardır.
