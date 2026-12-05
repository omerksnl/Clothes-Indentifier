# Bora İnceleme Özeti (`data/etiketli/omer/`)

## İncelenen Kapsam
- **Otomatik tutarlılık taraması:** `data/etiketli/omer/labels.csv` içindeki 598 etiketli fotoğrafın tamamı (10.473 satır) şema, koordinat sınırları, üst/alt giyim uygulanabilirlik kuralları, `waist_closure` çakışmaları ve arka plan renk noktaları açısından tarandı.
- **Gerçek görsel doğrulama:** `garment_type` uyuşmazlığı/belirsizliği, `unknown` görsel özellikler ve şüpheli renk noktası bayraklanan **31 fotoğraf** doğrudan açılıp kontrol edildi. Geri kalan fotoğraflar kontrol edilmiş sayılmamıştır.

## Düzeltilen Hata Türleri (`degisiklikler.csv`: 16 değişiklik / 11 fotoğraf)
- **Yanlış `collar_shape`:** `lcw_w51114z8_3b4b2d8629` bisiklet yaka kazakta `polo_collar` → `collarless` (kutu kaldırıldı).
- **Arka plan boşluğuna düşen renk ve bölge koordinatları:** `mango_37095848_382d082a54` pantolonda bacak arası beyaz boşlukta kalan `color` C1 ve `pattern`/`fabric_appearance` kutuları koyu gri pantolon bacağına taşındı, gerçek piksel RGB yeniden örneklendi.
- **Belirsiz bırakılan polo tişörtler ve sweatshirt:** Rehber gereği 4 polo yakalı tişört (`mango_27037165_6d3619061b`, `mango_37034110_3f1f75b183`, `mango_37052555_003f0388ee`, `mango_47071417_020366144c`) `unknown` → `tshirt` yapıldı (`scrape_corrections.csv` güncellendi). `mango_37042924_2b520df335` kadife kapüşonlu sweatshirt `unknown` → `sweatshirt`, `collar_shape` → `collarless`, `hood` → `present` olarak düzeltildi.
- **Görünür bağcık / doku / yanlış süsleme:** `lcw_s7m945z8_160d962cdb` bel bağcığı `["drawstring"]` + bölge kutusu eklendi; `lcw_w66834z8_1327f4bea9` (`ribbed`, `solid`), `lcw_w6gr40z8_3742653221` (`smooth`) tamamlandı; `lcw_w6ko52z8_9c8d101856` kamuflaj örgüde yanlış `decoration=["floral"]` → `["none"]` yapıldı.
- `labels.csv` ve `label_studio_predictions.json` senkronize edildi; `ai_labels.csv` ve karar kayıtlarına dokunulmadı; tüm satırlarda `needs_review` korundu.

## Sonraki İnceleyenin Dikkat Edeceği Noktalar
- `acik_sorunlar.csv` içinde 7 açık nokta bırakıldı (hibrit kapüşonlu gömlek, puantiye C2 piksel hizalaması, kemer/koyu renk nedeniyle seçilemeyen bel kapamaları).
- Yakın çekimlerde görünen doku/desen alanları korunup görünmeyen alanlar `not_visible` bırakılmalı; gereksiz dışlama yapılmamalı.
