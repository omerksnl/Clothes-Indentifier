# Ömer — ilk 600

600 ürünün doğrudan görsel ilk geçişi: 598 fotoğrafta AI etiketi var; hedefi belirsiz 2 fotoğraf dışlandı.
AI kökeni ve `needs_review` korunur. İlk etiketleme bitmiştir; Bora'nın incelemesi beklenir.

- `labels.csv`: güncel çalışma etiketleri; incelemenin kesin düzeltmeleri burada uygulanır.
- `ai_labels.csv`: ilk AI teslimi; karşılaştırma için değiştirilmez.
- `selection.csv`, `dataset_index.csv`: 600 seçim, ürün anahtarları ve dışlama durumları.
- `label_studio_predictions.json`: güncel etiketlerin Label Studio görünümü; düzeltmelerle tutarlı tutulur.
- `model_predictions.json`, `direct_decisions.json`, `manifest.json`: ilk geçişin karar ve köken kayıtları.
- `excluded_photos.csv`: dışlanan 2 fotoğraf ve gerekçeleri.
- `review_queue.csv`: belirsiz alanlar ve eksik çizimler; satır sayısı hatalı fotoğraf sayısı değildir.
- `proposed_regions_not_applied.json`: uygulanmamış kutu önerileri; görsel kontrol olmadan etikete çevrilmez.
- `scrape_corrections.csv`: kaynak düzeltme önerileri; ham kaynağa kendiliğinden uygulanmaz.

İlk geçiş hedefi fotoğraf başına 30 saniye + zor örnekte en fazla 20 ek saniyeydi.
Gerçek fotoğraf süreleri ölçülmedi. Bilinmeyen alanlar zorlanmadı.
Önceki denemeler `data/arsiv/` altında. Tek kullanımlık üretim kodu Git geçmişinde bulunabilir.
Bora değişikliklerini `data/inceleme/bora/` altına kaydeder.
