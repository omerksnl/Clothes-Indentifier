# Bora `[1200:]` Uygunluk ve Hedef Kutu Özeti (2026-12-10)

- **Kapsam:** Yalnızca `data/etiketli/bora/selection.csv[1200:]` (1.800 kayıt) incelendi; ilk 1.200 kayda ve diğer kişilerin verilerine dokunulmadı.
- **Görüntü uygunluğu / dışlama:** Yüksek `not_visible` ve `image_view=unknown` taramasıyla öne çıkan 12 fotoğraf görsel olarak açıldı; **8** kesin uygunsuz kayıt dışlandı (7 kumaş/detay makrosu + 1 hedef pantolonu kadrajda neredeyse görünmeyen fotoğraf).
- **Geçerli fotoğraflar korundu:** Kısmen kapalı veya model üzeri geçerli pantolon/üst fotoğrafları elenmedi; ham görüntüler ve fotoğraf kimlikleri değiştirilmedi.
- **Tablo eşitleme:** Dışlanan 8 kayıt ortak ve Bora kişisel `labels.csv`, `dataset_index.csv`, `excluded_photos.csv`, `review_queue.csv`, `bora/label_studio_predictions.json`, `review_status.json` ve manifestlerden (LF SHA-256) tutarlı şekilde eşitlendi.
- **Hedef kutu kapsamı:** 6 kıyafet türünün her birinden 50’şer olmak üzere toplam **300** model üzeri fotoğraf seçildi (`tshirt`, `shirt`, `trousers`, `sweater`, `sweatshirt`, `sweatpants`).
- **Kutu sonuçları:** `data/inceleme/emir/hedef_kutulari.csv` içine EXIF yönü düzeltilmiş orijinal piksel XYXY formatında **298** `ai_reviewed` hedef kıyafet kutusu ve **2** `uncertain` kayıt (`lcw_w6fd60z8_1c0549743b`, `lcw_w5hp00z8_2820b9414f` — hedef kıyafet ceket/kaban altında kısmen gizli) yazıldı.
- **Doğrulama:** 300 kaydın tamamında tekil `photo_id`, `[1200:]` kapsamı, dışlama çakışmaması, piksel sınırları (`0 <= x0 < x1 <= W`, `0 <= y0 < y1 <= H`) ve manifest hash’leri doğrulandı; insan doğrulaması iddia edilmedi.
