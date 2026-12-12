# Final B (`final_B_reviewed_v1`) Eğitim ve Karşılaştırma Raporu

Son B modeli, incelenmiş **10.169** eğitim fotoğrafı (`data commit 85317e744`, `code commit 854c313f7`) üzerinde ImageNet başlangıcından `notebooks/Training_Colab_Final_B.ipynb` ile eğitildi (eski B checkpoint’inden devam edilmedi). Test kümesi, ücretli API, yeni HP/seed taraması veya kullanıcı destekli kutu seçimi kullanılmadı.

## Ortam ve Sabit Ayarlar

- **Donanım / Ortam:** Google Colab **NVIDIA L4 (22.03 GiB)**, `bfloat16`, `micro_batch=4`, `effective_batch=32`, `peak_vram=0.925 GiB`.
- **Ayarlar:** `training_seed=423`, `source_seed=423` (sabit 8K yönlendirici), `encoder_lr=3e-5`, `head_lr=1e-3`, `weight_decay=1e-4`, V3 effective-batch masked-means loss, en fazla 25 epoch, `patience=5`, eşik `0.5`.
- **Süre ve Epoch:** `prepare` 6 dk, `train` 13 epoch tamamlandı (**en iyi epoch 8**, `2140.1 sn` ≈ 35,7 dk).

## Önceki B (Seed 423) vs Final B Karşılaştırması (Aynı Sabit 300 Validation)

| Model | Eğitim Fotoğrafı | Epoch (En iyi) | Süre (sn) | Macro-F1 | Tür Doğruluğu | Tüm Bilinen Ayrık Tam Eşleşme | RGB MAE ↓ | Color-Presence F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Önceki B (`v3_B_crop_lr3e5_colab`) | 8.383 | 20 (15) | 2607.9 | 0.681852 | **79.33%** | 33.33% | 33.215 | 0.7888 |
| **Final B (`final_B_reviewed_v1`)** | **10.169** | 13 (8) | 2140.1 | **0.686401** | 78.00% | **34.00%** | **32.767** | **0.8000** |
| **Fark (Final − Önceki)** | +1.786 | — | -467.8 | **+0.004548** | -1.33% | **+0.67%** | **-0.449** | **+0.0112** |

## Özellik ve Sunum / Kaynak Kırılımı

- **En güçlü iyileşmeler:** `neckline_shape` (`0.6159 → 0.7232`, `+0.1073`), `trouser_length` (`0.6055 → 0.6481`, `+0.0426`), `decoration` (`0.4236 → 0.4552`, `+0.0316`), `leg_shape` (`0.5237 → 0.5519`, `+0.0282`), `hood` (`0.9719 → 1.0000`, `+0.0281`).
- **Gerileyenler:** `pleats` (`-0.0678`), `collar_shape` (`-0.0347`), `waist_closure` (`-0.0294`), `pattern` (`-0.0274`), `garment_type` (`-0.0112`; tür bazlı F1: `shirt 0.8958`, `tshirt 0.7879`, `sweater 0.7789`, `sweatshirt 0.7706`, `sweatpants 0.7447`, `trousers 0.7103`).
- **Kaynak / sunum kırılımı (Final B):** `lcw` (`0.7293`, exact `32.56%`), `mango` (`0.6847`, exact `37.65%`); `product_only` (`0.8159`, exact `56.36%`), `flat_lay` (`0.7386`, exact `30.43%`), `model` (`0.6746`, exact `28.64%`).
- **Yorum notu:** Final B hem daha fazla veri (+1.786 fotoğraf) hem de düzeltilmiş eğitim etiketleri içerdiğinden bu karşılaştırma tek başına veri hacmi etkisini etiket düzeltmelerinden izole etmez.

## Ağırlık ve Handoff Paketi

Büyük ağırlıklar Git’e eklenmedi. Tam teslim paketi Google Drive üzerinde hazırdır:
- **Paket:** `/MyDrive/CS423/experiments_final_B_reviewed_v1/final_B_reviewed_v1_demo_handoff.zip` (`98,616,814` bayt, 48 dosya — `best.pt`, `run.json`, `history.json`, `training_summary.json`, `validation_metrics.json`, `validation_predictions.json`, `validation_analysis/`, `boxes.json`, `final_manifest.json`)
- **ZIP SHA-256:** `4dfbe28516fbaad11857b1a7c1f548660fd5e97a722e2d99ba71e998269eb20b`
- **Paylaşım bağlantısı:** *(Kullanıcı tarafından Drive klasörü `CS423/experiments_final_B_reviewed_v1` ve önceki `Clothes_Identifier_V3_BCD` paylaşıma açıldığında indirme linki ekibe iletilecektir.)*
