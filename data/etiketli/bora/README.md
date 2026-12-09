# Bora — toplam 2.400 ürün

Kümülatif 2.400 seçim (`0:1200` ilk iki tur, `1200:1800` `20261207` turu, `1800:2400` `20261208` turu).
Etiketli fotoğraf: 2.400; dışlanan: 0; etiketlenecek: 0.
Bu sayılar insan doğrulaması anlamına gelmez; `20261208` yeni 600 fotoğraf (`1800:2400`) Emir'in ekip incelemesini bekler.

- `selection.csv`, `dataset_index.csv`: bütün 2.400 seçim (`1800:2400` `20261208` turu).
- `labels.csv`: ortak tablodan bu kişiye ayrılan güncel etiketler (köken sütunlarıyla).
- `tasks.json`: 2.400 fotoğrafın kaynak bağlamı; `annotation_status` tamamlanan/bekleyeni ayırır.
- `label_studio_predictions.json`: 2.400 görevin güncel Label Studio görünümü.
- `ai_labels.csv`, `new600_ai_labels.csv`, `new600_decisions.json`, `new600_summary.json`, `ai_labels_20261207.csv`, `round_20261207_summary.json`: geçmiş AI teslimleri, korunur.
- `ai_labels_20261208.csv`, `round_20261208_summary.json`: `20261208` yeni 600'ün ilk AI çıktısı (`gemini-4-hydrogen-direct-visual`) ve kapsam özeti, korunur.
- `manifest.json`: güncel sayılar, seçim dağılımı ve LF-normalize dosya hash'leri.

Ortak güncel çalışma `data/etiketli/labels.csv` içindedir. Düzeltme sonrası kişisel CSV/JSON ve manifesti de eşitle. İlk AI teslimlerini değiştirme.

Model promptu: `docs/annotation_review_prompt.md`.
