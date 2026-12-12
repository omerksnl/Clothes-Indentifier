# V3 B Çoklu Seed Doğrulaması (Seed 423, 466, 2026)

Kazanan **B** yapılandırması (`v2` kırpımları, `encoder_lr=3e-5`, `head_lr=1e-3`, `weight_decay=1e-4`, V3 effective-batch masked-means loss, `micro_batch=4`, `effective_batch=32`, `bfloat16`, eşik `0.5`) ImageNet başlangıcından **seed 466** ve **seed 2026** ile sıfırdan eğitildi ve tamamlanmış **seed 423** ile karşılaştırıldı. Test kümesi ve ücretli API çalıştırılmadı; başarısız koşu yok.

## Seed Ayrımı ve Ortam Doğrulaması

- **Sabit kaynak yönlendirici:** `pipeline_v3.py` (`--source-seed 423 --training-seed <466|2026>`) ile 8K kaynak yönlendirici `seed=423` olarak sabit tutuldu; `run.json` içinde `seed=466, training_seed=466, source_seed=423` ve `seed=2026, training_seed=2026, source_seed=423` doğrulandı.
- **Ortam (üç seed birebir aynı):** Google Colab **NVIDIA L4 (24 GB VRAM)**, `bfloat16`, `torch==2.7.1+cu118`, `torchvision==0.22.1+cu118`, `Pillow==12.0.0`, `transformers==4.57.3`, `numpy==2.2.6`, `scikit-learn==1.7.2`.
- **Veri ve kutular:** Sabit `d700aea20e5085509acdc27f5e06c7c0ae83a650` snapshot (8.383 eğitim / 300 validation) ve donmuş V2 kutuları (yeniden dedektör çalıştırılmadı).

## 3-Seed Validation Sonuçları (300 Fotoğraf)

| Koşu | Training Seed | Source Seed | Epoch (En iyi) | Süre (sn) | Macro-F1 | Tür Doğruluğu | Tüm Bilinen Ayrık Tam Eşleşme | RGB MAE ↓ | Color-Presence F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v3_B_crop_lr3e5_colab` | 423 | 423 | 20 (15) | 2607.9 | 0.681852 | 79.33% | 33.33% | 33.215 | 0.7888 |
| `v3_B_crop_lr3e5_s466` | 466 | 423 | 13 (8) | 1609.3 | **0.683111** | **80.33%** | **35.33%** | 32.769 | 0.7951 |
| `v3_B_crop_lr3e5_s2026` | 2026 | 423 | 10 (5) | 1211.7 | 0.680214 | 75.33% | 30.33% | **32.084** | **0.7982** |
| **Ortalama ± Std (3 seed)** | — | — | 14.3 ± 5.1 (9.3 ± 5.1) | 1809.6 ± 719.3 | **0.681726 ± 0.001453** | **78.33% ± 2.65%** | **33.00% ± 2.52%** | **32.690 ± 0.570** | **0.7940 ± 0.0048** |

## Sonuç ve Yorum

- **B’nin kazanımı tek seed’e bağlı değildir:** Üç seed’in tamamı `0.6802 – 0.6831` bandında (std yalnızca `0.001453`) toplandı ve her biri A’nın (`0.669418`) `+0.0108` ila `+0.0137` üzerinde yer aldı.
- **Varyans notu:** Toplam Macro-F1 çok kararlı olsa da `garment_type` (`0.7830 ± 0.0266`) ve `sleeve_length` (`0.7522 ± 0.0879`) seed’e göre daha fazla oynaklık gösterdi; erken durma epoch’u 5–15 arasında değişti. Ayrıntılı özellik kırılımı `features.csv` içindedir.

## Seed 423 B Handoff Paketi ve Envanteri

Büyük ağırlık dosyaları Git’e eklenmedi. Seed 423 B’nin tüm gerekli dosyaları (`best.pt`, `run.json`, `history.json`, `training_summary.json`, `validation_metrics.json`, `validation_predictions.json`, `input_manifest.json`, `hardware.json`, `photo_ids.json`, `crops/boxes.json`) tek arşivde paketlendi:

- **Paket:** `V3_B_seed423_handoff.zip` (`93,146,060` bayt)
- **Drive konumu:** `/MyDrive/Clothes_Identifier_V3_BCD/V3_B_seed423_handoff.zip` (ayrıca `finetune_seed466_v3_B_crop_lr3e5_s466/` ve `finetune_seed2026_v3_B_crop_lr3e5_s2026/` aynı klasördedir)
- **Tam dosya envanteri ve SHA-256:** `seed423_handoff_inventory.csv`
- **Paylaşım bağlantısı:** *(Kullanıcı tarafından Google Drive’da `Clothes_Identifier_V3_BCD` klasörü "Bağlantıya sahip olan herkes — Görüntüleyen" olarak paylaşıldığında link buraya eklenecektir.)*
