# Son Eğitim Veri Hazırlığı ve Sabitleme Raporu (10.8K / Yeni 1.8K)

- **Sabitlenen veri commit’i:** `882622df6a3606b59ff4d503c80cccdc8f1d1605`
- **Eğitim manifesti:** `training_manifest.csv` (`10,174` kayıt, LF SHA-256: `72aaa48de3457f10d1854d94d04a8c24df38ee2e699e79a073b7d670e2b56193`)
- **Mevcut incelemeler korundu:** `data/etiketli/review_status.json` içindeki `8,975` tamamlanmış parmak izi ve held-out etiketleri değiştirilmedi; eğitim/demo/sunum kodlarına dokunulmadı.

## Kalite ve Sızıntı Kontrolleri (Yeni 1.8K + Toplam 10.8K)

- **Şema ve dosya bütünlüğü:** Resmi `experiment_data.load_records` tüm `10,774` etiketli kaydı hatasız yükledi; yeni 1.8K içinde eksik etiket (`0`), eksik/bozuk görüntü (`0`), yinelenen `photo_id` (`0`), tam SHA-256 kopyası (`0`) ve manifest hash uyumsuzluğu (`0`) yok.
- **Held-out izolasyonu (300 validation + 300 test):** Yeni 1.8K ile sabit held-out arasında `photo_id` çakışması `0`, `product_id` çakışması `0`, algısal yakın kopya (`RGB64 MAE<=3` ve `frac(>12)<=0.01`) `0`.
- **Hariç bırakılan kayıtlar:** Toplam `26` dışlanan kaydın gerekçeli tam listesi `excluded_records.csv` içindedir. Yeni 1.8K turundan yalnızca **1** kayıt dışlanmıştır: `mango_47061549_5470e2afea` (*Selected target is shorts, outside six garment classes*).

## Son Geçerli Eğitim Seti Dağılımları (`10,174` Kayıt: `8,375` Önceki + `1,799` Yeni 1.8K)

- **Kıyafet türü (`garment_type`):** `trousers`: 1.896 (+298), `shirt`: 1.889 (+303), `tshirt`: 1.871 (+303), `sweatshirt`: 1.761 (+323), `sweater`: 1.713 (+336), `sweatpants`: 1.032 (+236), `unknown`: 12 (+0)
- **Kaynak (`source`):** `lcw`: 6.060 (+406), `mango`: 1.441 (+78), `koton`: 1.253 (+689), `defacto`: 942 (+466), `loft`: 478 (+160)
- **Fotoğraf sunumu (`presentation`):** `model`: 7.785 (+1.672), `product_only`: 1.200 (+127), `flat_lay`: 1.183 (+0), `unknown`: 5 (+0), `hanger`: 1 (+0)
