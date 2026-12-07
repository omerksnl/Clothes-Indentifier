# Bora — toplam 1.800 ürün

Kümülatif 1.800 seçim: beş türden (`tshirt`, `shirt`, `trousers`, `sweater`, `sweatshirt`) 320'şer ve `sweatpants` türünden 200 ürün (`1200:1800` aralığı `20261207` turudur; bu turda yeni `sweatpants` yoktur).
Etiketli fotoğraf: 1.800; dışlanan: 0; etiketlenecek: 0.
Bu sayılar insan doğrulaması anlamına gelmez; yeni 600 fotoğraf Emir'in ekip incelemesini bekler.

- `selection.csv`, `dataset_index.csv`: bütün 1.800 seçim (`0:1200` önceki turlar, `1200:1800` `20261207` turu).
- `labels.csv`: ortak tablodan bu kişiye ayrılan güncel etiketler (köken sütunlarıyla).
- `tasks.json`: 1.800 fotoğrafın kaynak bağlamı; `annotation_status` tamamlanan/dışlanan/bekleyeni ayırır.
- `label_studio_predictions.json`: 1.800 görevin güncel Label Studio görünümü.
- `ai_labels.csv`: ilk 600'ün orijinal AI teslimi, korunur.
- `new600_ai_labels.csv`, `new600_decisions.json`, `new600_summary.json`: ikinci 600'ün ilk AI çıktısı ve kapsam özeti, korunur.
- `ai_labels_20261207.csv`, `round_20261207_summary.json`: `20261207` yeni 600'ün ilk AI çıktısı ve kapsam özeti.
- `manifest.json`: güncel sayılar, seçim dağılımı ve LF-normalize dosya hash'leri.

Ortak güncel çalışma `data/etiketli/labels.csv` içindedir. Düzeltme sonrası kişisel CSV/JSON ve manifesti de eşitle. İlk AI teslimlerini değiştirme.

Model promptu: `docs/annotation_review_prompt.md`.
