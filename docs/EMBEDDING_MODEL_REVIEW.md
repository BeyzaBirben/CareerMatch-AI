# E5 Small model incelemesi

Doğrulama tarihi: **24 Kasım 2026**. İncelenen model:
`intfloat/multilingual-e5-small`.
Değişmez revision: `614241f622f53c4eeff9890bdc4f31cfecc418b3`.

## Kaynaklar ve doğrulanan özellikler

- [Sabit revision model kartı](https://huggingface.co/intfloat/multilingual-e5-small/blob/614241f622f53c4eeff9890bdc4f31cfecc418b3/README.md)
- [Depo metadata API](https://huggingface.co/api/models/intfloat/multilingual-e5-small)
- [Sabit config.json](https://huggingface.co/intfloat/multilingual-e5-small/blob/614241f622f53c4eeff9890bdc4f31cfecc418b3/config.json)
- [Sentence Transformers modülleri](https://huggingface.co/intfloat/multilingual-e5-small/blob/614241f622f53c4eeff9890bdc4f31cfecc418b3/modules.json)
- [Sequence ayarları](https://huggingface.co/intfloat/multilingual-e5-small/blob/614241f622f53c4eeff9890bdc4f31cfecc418b3/sentence_bert_config.json)
- [Pooling ayarları](https://huggingface.co/intfloat/multilingual-e5-small/blob/614241f622f53c4eeff9890bdc4f31cfecc418b3/1_Pooling/config.json)

Kart/depo metadata'sı MIT lisansı bildiriyor. Model kartı 12 katman ve 384 boyut
belirtiyor; config'te num_hidden_layers=12, hidden_size=384 ve
max_position_embeddings=512 doğrulandı. Model BERT mimarisi ve
XLM-Roberta tokenizer'ı kullanıyor. Yerel Sentence Transformers yüklemesi,
384 boyut ve 512 sequence sınırını ayrıca doğruladı.

Modül dizisi yalnızca Transformer → mean-token Pooling → Normalize.
Sentence ayarlarında do_lower_case=False ve max_seq_length=512.
Safetensors ağırlığı mevcut; alternatif PyTorch bin, ONNX ve OpenVINO dosyaları
indirilmedi. Model bizim tarafımızdan eğitilmedi veya fine-tune edilmedi.
Kullanım frozen pretrained zero-shot retrieval'dır.

## Lisans ve veri kökeni ayrımı

MIT, seçili model kartının/deposunun lisans beyanıdır. Depoda ayrı bir LICENSE
dosyası gözlenmedi; lisans kanıtı kart metadata'sıdır.
Model kartı eğitim kaynakları ve önceki model başlangıcını açıklar; bu görev
bütün upstream eğitim verilerinin haklarını bağımsız olarak denetlemiş değildir.

`nonameee12233/job-resume-matching` veri setinin çözümlenmemiş lisansı ayrı bir
konudur. Bu veri seti indirilmedi, kullanılmadı ve Task 02 korumaları değiştirilmedi.
Modeli indirmek, bu veri setine kullanım izni vermez.

## Seçim gerekçesi ve alternatifler

E5 Small, çok dilli ve asimetrik query/passage retrieval kullanımı için seçildi.
384 boyut, CPU ve yerel veri işleme hedeflerine uygun bir başlangıç maliyeti sağlar.
[Multilingual E5 Base](https://huggingface.co/intfloat/multilingual-e5-base)
768 boyutludur; daha geniş vektör temsili gerektirir. İki model arasında bu
projede gerçek hız/kalite karşılaştırması yapılmadı.

[Paraphrase Multilingual MiniLM L12 v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
çok dilli cümle temsili için geçerli bir alternatiftir. E5'in belgelenmiş farklı
query/passage kullanımı bu görevdeki retrieval düzeniyle örtüştüğü için E5 seçildi.
Bu gerekçe E5'in alternatiften üstün olduğunun deneysel kanıtı değildir.
İngilizceye odaklı modeller EN/TR hedefi için birincil tercih edilmedi.
Dış embedding servisleri CV metnini dışarı aktarmama gereksinimini karşılamaz.
Alternatiflerin ağırlıkları indirilmedi.

## Gerçek edinme ve bütünlük

`scripts/download_embedding_model.py` yalnızca yukarıdaki sabit repo/revision'ı indirir.
Seçilen 10 dosyanın toplamı **493.292.828 bayt**; model.safetensors
**470.641.600 bayt**. Bunlar payload dosya boyutlarıdır; manifest, küçük Hub cache
metadata'sı veya ağ yeniden denemelerinin toplam transferi değildir.

| Dosya | Bayt |
|---|---:|
| model.safetensors | 470641600 |
| tokenizer.json | 17082730 |
| sentencepiece.bpe.model | 5069051 |
| README.md | 497538 |
| config.json | 655 |
| tokenizer_config.json | 443 |
| modules.json | 387 |
| 1_Pooling/config.json | 200 |
| special_tokens_map.json | 167 |
| sentence_bert_config.json | 57 |

Ağırlık SHA-256:
`1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477`.

Her dosyanın boyutu ve SHA-256 özeti yerel manifest'te saklanır; LFS SHA-256 bilgisi
bulunan dosyalarda Hub metadata'sıyla da karşılaştırılır. İlk indirmede bir CDN
okuma zaman aşımı yaşandı; indirme devam ettirilerek tamamlandı.
Doğrulanmış mevcut revision yeniden kullanılır. Yarım indirmeler .partial altında
kalır; tam doğrulama bitmeden geçerli model dizini olarak yayımlanmaz.
Farklı mevcut model dosyaları sessizce değiştirilmez.

Dosyalar Git dışındaki artifacts/embeddings/models/<revision> altındadır.
Yükleyici dosya hash'lerini, modül listesini, tokenizer/architecture sınırlarını ve
remote auto_map bulunmamasını kontrol eder. Safetensors zorunludur.
Checksum kaynak kimliği için dijital imza değildir; yerel model dizini uygulamanın
güvenilir alanıdır ve anonim yüklemelere açılmamalıdır.

## Sınırlamalar ve gerçek doğrulama

Kart E5 prefix'lerini, 512 token sınırını, diller arasında kalite farkını ve
skorların dar/yüksek aralıkta kümelenebileceğini açıklar. Sınırın ötesindeki içerik
uygulamada gerçek tokenizer ile parçalanır; ilk 512 token'a sessizce kesilmez.
Yüksek kosinüs kişinin uygunluğu veya işe alınma olasılığı değildir.

Yerel CPU smoke testi ağ soketleri engellenerek çalıştı. EN/TR encode, 384 boyut,
sonlu L2 vektörler, üç parçalı uzun belge ve tekrar üretilebilirlik doğrulandı.
Tekrar farkı 0.0; tolerans 1e-5. İlgili sentetik ilanın kosinüsü 0.94544,
ilgisiz ilanın 0.73618 bulundu. Bu iki örnek genel kalite garantisi değildir.
Karşılaştırma ve performans: [MODEL_COMPARISON.md](MODEL_COMPARISON.md),
[SEMANTIC_EMBEDDINGS.md](SEMANTIC_EMBEDDINGS.md).
