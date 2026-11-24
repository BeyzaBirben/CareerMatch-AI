# Sentetik TF-IDF fixture'ları

training.json yalnızca train, evaluation.json yalnızca held-out test verisidir.
24 eğitim metni ve 10 ayrı senaryo bu görev için sentetik olarak oluşturuldu.
Gerçek CV, kişi bilgisi veya unresolved dataset türevi içermez.

Her değerlendirme ilanına elle 0–3 relevance verildi:
0 ilgisiz, 1 kısmi, 2 ilgili, 3 güçlü ilgili.
Etiketleme aynı geliştiriciye aittir; kör veya gerçek dünya değerlendirmesi değildir.
Katalog dışı QuasarVector/FluxCompiler sözcükleri yalnızca OOV davranışını sınar;
gerçek beceri taksonomisine eklenmemiştir.

Genel Türkçe sözcüklerin yanıltıcı etkisi ve ortak kelimesiz dil çifti farkı
bilerek raporlanır. Test sonuçlarına göre varsayılan df/stopword ayarı yapılmadı.
Ölçülmüş sonuçlar ve metrik tanımları: docs/TFIDF_BASELINE.md.
