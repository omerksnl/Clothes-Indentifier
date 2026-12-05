# Emir — 600 ürün teslimi

600 ürünün doğrudan görsel ilk geçişi: 600 fotoğrafta AI etiketi var; 0 fotoğraf dışlandı.
AI kökeni (`gemini-4-neon-direct-visual`) ve `needs_review` durumu korunur. Sonraki inceleyen henüz atanmadı.

- `labels.csv`: güncel çalışma etiketleri (11016 satır).
- `ai_labels.csv`: ilk AI teslimi; karşılaştırma için değiştirilmez.
- `label_studio_predictions.json`: güncel etiketlerin Label Studio görünümü.
- `selection.csv`, `tasks.json`, `manifest.json`: ilk 600 seçim ve kaynak önerileri korunur.
- `dataset_index.csv`: 600 seçimin etiketli/dışlanmış durum tablosu.
- `excluded_photos.csv`: dışlanan fotoğraflar ve gerekçeleri.
- `review_queue.csv`: belirsiz alanlar ve eksik çizimler (107 satır).
- `scrape_corrections.csv`: mağaza kaynağıyla farklar (2346 satır).
