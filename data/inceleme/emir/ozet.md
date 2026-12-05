# Emir İnceleme Özeti (`data/etiketli/bora/`)

## İncelenen Kapsam
- **Otomatik tutarlılık taraması:** `data/etiketli/bora/labels.csv` içindeki 600 fotoğrafın tamamı (10.802 satır) şema, koordinat sınırları, üst/alt giyim uygulanabilirlik kuralları, `hood` tutarlılığı ve şüpheli renk noktaları açısından tarandı.
- **Gerçek görsel doğrulama:** Şüpheli açık tonlu renk noktaları (16), `review_queue.csv` içindeki `fit` dışı belirsizlik (1) ve ön görünümlü kişi üzerinde `hood=absent` işaretlenen sweatshirt'ler (14) olmak üzere **31 fotoğraf** doğrudan açılıp kontrol edildi. Geri kalan fotoğraflar kontrol edilmiş sayılmamıştır.

## Düzeltilen Hata Türleri (`degisiklikler.csv`: 15 değişiklik / 15 fotoğraf)
- **Ön görünümde `hood=absent` → `not_visible` (14 sweatshirt):** Kişi üzerinde yalnızca ön yüzü görünen ve ense/sırtı kapalı 14 sweatshirt'te rehber gereği `hood` değeri `not_visible` olarak düzeltildi.
- **İç yüzey vs dış yüzey kumaş görünümü (1 eşofman altı):** `lcw_w6lg21z8_41582ffb30` kıvrılmış paça yakın çekiminde iç şardonlu doku (`fleece_fuzzy`) yerine ana dış yüzey olan `smooth` seçildi ve kumaş kutusu dış yüzeye taşındı (`[18.0, 14.0, 40.0, 32.0]`).
- Şüpheli bayraklanan 16 renk noktasının tamamının gerçekte açık mavi/çizgili/bej hedef kıyafet üzerinde olduğu doğrulandı, değiştirilmedi.
- `labels.csv` ve `label_studio_predictions.json` senkronize edildi; `ai_labels.csv` korunmuştur.

## Sonraki İnceleyenin Dikkat Edeceği Noktalar
- `lcw_w6lg21z8_41582ffb30` yakın çekiminde `image_view=unknown` korundu (`acik_sorunlar.csv`).
- Kıvrılmış paça veya açık fermuarlı fotoğraflarda kumaş görünümü ve renk örneği her zaman **dış ana yüzeyden** alınmalıdır.
