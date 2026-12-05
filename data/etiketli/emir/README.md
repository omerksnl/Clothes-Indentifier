# Emir — toplam 1.200 ürün

Altı türün her birinden 200 seçim var: ilk 600 + yeni 600 (yeni seçimde her türden 100).
Etiketli fotoğraf: 600; dışlanan: 0; etiketlenecek: 600.
Bu sayılar insan doğrulaması anlamına gelmez.

- `selection.csv`, `dataset_index.csv`: bütün 1.200 seçim. İlk 600 eski, son 600 yeni ektir.
- `labels.csv`: ortak tablodan bu kişiye ayrılan güncel etiketler; bekleyen görseller için sahte etiket satırı yoktur.
- `tasks.json`: 1.200 fotoğrafın kaynak bağlamı; `annotation_status` tamamlanan/dışlanan/bekleyeni ayırır.
- `label_studio_predictions.json`: 1.200 görevin görünümü; yeni arkadaş verilerindeki `retailer-seed-unreviewed` kayıtları görsel AI etiketi değildir.
- `ai_labels.csv`: ilk 600'ün orijinal AI teslimi, korunur.
- `manifest.json`: güncel sayılar, seçim dağılımı ve dosya hash'leri.

Ortak güncel çalışma `data/etiketli/labels.csv` içindedir. Bu dosyadan kişisel görünümü
`labeler=emir` ile süz; ilk beş sütunu koru. Düzeltme sonrası kişisel CSV/JSON ve
manifesti de eşitle. İlk AI teslimlerini değiştirme.
Eski karar dosyaları ilk teslimin kaydıdır; 1.200'lük seçim sayılmaz. Geçersiz kalan eski 600'lük notebooklar kaldırıldı.

Yeni etiketlenecek 600: `data/etiketlenecek/emir/`.
Model promptu: `docs/annotation_review_prompt.md`.
