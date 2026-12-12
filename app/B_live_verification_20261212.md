# Gerçek V3 B Demo Doğrulama Kaydı (2026-12-12)

- **B checkpoint:** `finetune_seed423_v3_B_crop_lr3e5_colab/best.pt` (`epoch=15`, `checkpoint_sha256=a60fff414b0c`, `pipeline_version=3`, `v3_policy=v2`, varsayılan multilabel eşiği `0.5`)
- **8K yönlendirici:** `finetune_trainall_seed423_8k_reviewed_v1/best.pt`
- **Ortam:** Google Colab NVIDIA T4 (`cuda`) + CPU (`cpu`) doğrulaması
- **Birim testleri:** `python -m unittest discover -s tests -p "test_app_inference.py" -v` → **7/7 OK** (20.48 sn)

## Canlı Kontrol Sonuçları (`mode='pipeline_v2'`)

| Kontrol | `photo_id` | Gerçek Tür | Tahmin (`raw_score`) | Kırpım / Kutu | Süre | Cihaz |
|---|---|---|---|---|---:|---|
| Tek ürün (`product_only`) | `mango_87018653_8cec7e5b2a` | `tshirt` | **Tişört** (`1.000`) | `cropped` `[18, 29, 353, 306]` | 4.766 sn *(ilk yükleme)* | `cuda` |
| Kişi üzeri #1 (`model`) | `mango_37094111_4d94cfca77` | `shirt` | **Gömlek** (`1.000`) | `cropped` `[81, 89, 221, 246]` | 0.221 sn *(önbellek)* | `cuda` |
| Kişi üzeri #2 (`model`, ardışık) | `mango_37061360_06e58ff35d` | `trousers` | **Pantolon** (`0.998`) | `cropped` `[112, 164, 258, 512]` | 0.226 sn *(önbellek)* | `cuda` |
| Kısmen örtülü (`model`) | `lcw_w6fd60z8_1c0549743b` | `tshirt` | **Tişört** (`0.996`) | `cropped` `[90, 76, 294, 283]` | 0.217 sn *(önbellek)* | `cuda` |
| Bozuk dosya | geçici bozuk `.jpg` | — | Temiz Türkçe hata (`Dosya geçerli bir görsel olarak okunamadı...`) | — | — | `cuda` |
| CPU yolu | `mango_87018653_8cec7e5b2a` | `tshirt` | **Tişört** | `cropped` | 21.315 sn | `cpu` |

## Ekran Görüntüsü
![V3 B canlı kontrol görselleri](screenshots/v3_B_live_checks_20261212.jpg)
