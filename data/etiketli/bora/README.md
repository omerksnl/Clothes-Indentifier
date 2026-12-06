# Bora — toplam 1.200 ürün

Altı türün her birinden 200 seçim var: ilk 600 + yeni 600 (yeni seçimde her türden 100).
Etiketli fotoğraf: 1200; dışlanan: 0; etiketlenecek: 0.
Bu sayılar insan doğrulaması anlamına gelmez.

- `selection.csv`, `dataset_index.csv`: bütün 1.200 seçim. İlk 600 eski, son 600 yeni ektir.
- `labels.csv`: ortak tablodan bu kişiye ayrılan güncel etiketler.
- `tasks.json`: 1.200 fotoğrafın kaynak bağlamı; `annotation_status` tamamlanan/dışlanan/bekleyeni ayırır.
- `label_studio_predictions.json`: 1.200 görevin güncel Label Studio görünümü.
- `ai_labels.csv`: ilk 600'ün orijinal AI teslimi, korunur.
- `new600_ai_labels.csv`, `new600_decisions.json`, `new600_summary.json`: yeni 600'ün ilk AI çıktısı ve kapsam özeti.
- `manifest.json`: güncel sayılar, seçim dağılımı ve dosya hash'leri.

Ortak güncel çalışma `data/etiketli/labels.csv` içindedir. Bu dosyadan kişisel görünümü
`labeler=bora` ile süz; ilk beş sütunu koru. Düzeltme sonrası kişisel CSV/JSON ve
manifesti de eşitle. İlk AI teslimlerini değiştirme.

Model promptu: `docs/annotation_review_prompt.md`.
