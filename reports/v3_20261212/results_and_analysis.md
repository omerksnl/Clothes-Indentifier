# V3 Deneyleri (B, C, D) Sonuçları ve A/B/C/D Karşılaştırması

B, C ve D koşuları ImageNet başlangıcıyla sıfırdan tamamlandı (A tekrar eğitilmedi; iptal edilen eski B checkpoint’i kullanılmadı). Test kümesi çalıştırılmadı ve ücretli API çağrısı yapılmadı.

## Ortam ve Sabit Ayarlar

- **Veri snapshot:** `d700aea20e5085509acdc27f5e06c7c0ae83a650` (8.383 eğitim, aynı sabit 300 validation fotoğrafı).
- **Ortak eğitim ayarları:** `seed=423`, `head_lr=1e-3`, `weight_decay=1e-4`, `epochs=25`, `patience=5`, `micro_batch=4`, `effective_batch=32`, V3 effective-batch masked-means loss, donmuş V2 kutuları.
- **Paketler (A/B/C/D birebir aynı):** `torch==2.7.1+cu118`, `torchvision==0.22.1+cu118`, `numpy==2.2.6`, `scikit-learn==1.7.2`, `Pillow==12.0.0`, `transformers==4.57.3`, `bfloat16`.
- **Ortam farkı ve sınırlamalar:** A koşusu yerel **NVIDIA GeForce RTX 4050 Laptop GPU** üzerinde (72,3 dk); B, C ve D koşuları **Google Colab NVIDIA L4 (24 GB VRAM)** üzerinde koştu. B, C ve D kendi aralarında tamamen eşleşmiş ortamda çalıştı; ancak **B−A karşılaştırması farklı GPU nedeniyle tam kontrollü değildir** ve tüm sonuçlar **tek seed (423)** validation kanıtıdır.

## A / B / C / D Karşılaştırma Tablosu (300 Validation Fotoğrafı)

| Koşu | Politika | Encoder LR | GPU | Epoch (En iyi) | Süre (sn) | Macro-F1 | Tür Doğruluğu | Tüm Bilinen Ayrık Tam Eşleşme | RGB MAE ↓ | Color-Presence F1 |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Full image 8K | `full_image` | 1e-5 | RTX 4050 | — | — | 0.645101 | 78.00% | 25.33% | 33.615 | 0.7852 |
| Legacy V2 | `v2` | 1e-5 | RTX 4050 | — | — | 0.661123 | 79.33% | 30.67% | 33.002 | 0.8022 |
| **A** (`v3_A_crop_lr1e5`) | `v2` | 1e-5 | RTX 4050 | 20 (15) | 4340.9 | 0.669418 | **80.00%** | **34.00%** | 33.375 | **0.8000** |
| **B** (`v3_B_crop_lr3e5_colab`) | `v2` | 3e-5 | NVIDIA L4 | 20 (15) | 2607.9 | **0.681852** | 79.33% | 33.33% | **33.215** | 0.7888 |
| **C** (`v3_C_upper_only_lr3e5_colab`) | `upper_only` | 3e-5 | NVIDIA L4 | 24 (19) | 3070.2 | 0.679671 | 79.67% | 32.00% | 33.603 | 0.7939 |
| **D** (`v3_D_full_image_lr3e5_colab`) | `full_image` | 3e-5 | NVIDIA L4 | 11 (6) | 1283.3 | 0.668343 | 76.67% | 25.33% | 33.723 | 0.7899 |

## Hipotez Değerlendirmesi

1. **B − A (Encoder LR: `3e-5` vs `1e-5`) — Desteklendi (Macro-F1 `+0.012435`):**
   - `v2` kırpımlarıyla `encoder_lr=3e-5` (B), validation Macro-F1’i `0.669418`’den **`0.681852`**’ye yükseltti ve RGB MAE’yi `33.375` → `33.215` iyileştirdi.
   - Ancak tür doğruluğu (`%80.00` → `%79.33`, -2 fotoğraf) ve tam eşleşme (`%34.00` → `%33.33`, -2 fotoğraf) hafif geriledi; ayrıca A (RTX 4050) ve B (L4) farklı GPU’larda çalıştığı için saf nedensellik iddiası sınırlıdır.

2. **C − B (Alt giyimde bağlam: `upper_only` vs `v2`) — Desteklenmedi (Macro-F1 `-0.002181`):**
   - Aynı L4 ortamında alt giyimde tam görüntü kullanmak (C), B’ye kıyasla Macro-F1’i (`0.681852` → `0.679671`), tam eşleşmeyi (`%33.33` → `%32.00`) ve RGB MAE’yi (`33.215` → `33.603`) hafif düşürdü; yalnızca tür doğruluğu `%79.33` → `%79.67` (+1 fotoğraf) arttı.

3. **D − B/C (Tam görüntü kontrolü: `full_image` vs `v2` / `upper_only`) — Yerelleştirme açıkça üstün:**
   - Aynı V3 kaybı ve `3e-5` LR ile tam görüntü (D), 11. epoch’ta erken durdu (`0.668343`, B’nin `-0.013509`, C’nin `-0.011328` gerisinde; tür doğruluğu `%76.67`, tam eşleşme `%25.33`). V2 kırpımının katkısı net şekilde doğrulandı.

4. **Multilabel Eşik Kalibrasyonu (`thresholds_v3.crossfit`, En İyi Koşu B) — Desteklenmedi (Nötr / Hafif Negatif):**
   - B’nin 300 validation fotoğrafı üzerindeki sigmoid olasılıkları kaydedildi (`PROB_05_MISMATCHES=0`) ve 5 katlı tür-katmanlı `crossfit` (`min_support=10`) uygulandı.
   - Toplam Macro-F1: `0.681852` → `0.681622` (`-0.000230`); tam eşleşme `%33.33` değişmedi.
   - `waist_closure` Macro-F1 `0.8496` → `0.8544` (+0.0048) iyileşirken `decoration` Macro-F1 `0.4236` → `0.4160` (-0.0075) geriledi. `fabric_appearance` kategorik olduğu için etkilenmedi.
   - Not: Aynı validation kümesi model seçimi için kullanıldığından bu sonuç bağımsız test başarısı değil, geliştirme tanısıdır.

## En İyi Koşu (B) Özellik Bazında Validation Metrikleri

- `garment_type`: Macro-F1 `0.7926`, Acc `79.33%`
- `neckline_shape`: Macro-F1 `0.6159`, Acc `69.07%`
- `collar_shape`: Macro-F1 `0.6886`, Acc `86.80%`
- `sleeve_length`: Macro-F1 `0.7306`, Acc `93.60%`
- `pattern`: Macro-F1 `0.7389`, Acc `85.00%`
- `hood`: Macro-F1 `0.9719`, Acc `96.97%`
- `fabric_appearance`: Macro-F1 `0.4319`, Acc `83.95%`
- `leg_shape`: Macro-F1 `0.5237`, Acc `57.50%`
- `trouser_length`: Macro-F1 `0.6055`, Acc `78.75%`
- `pleats`: Macro-F1 `0.8095`, Acc `91.25%`
- `decoration` (multilabel): Macro-F1 `0.4236`, Micro-F1 `0.8968`
- `waist_closure` (multilabel): Macro-F1 `0.8496`, Micro-F1 `0.8627`

## Checkpoint ve Ayrıntılı Dosya Konumları

Büyük checkpoint ve tahmin dosyaları Git’e eklenmedi; tamamı Google Drive yedek klasöründe saklandı:
- `/MyDrive/Clothes_Identifier_V3_BCD/finetune_seed423_v3_B_crop_lr3e5_colab/`
- `/MyDrive/Clothes_Identifier_V3_BCD/finetune_seed423_v3_C_upper_only_lr3e5_colab/`
- `/MyDrive/Clothes_Identifier_V3_BCD/finetune_seed423_v3_D_full_image_lr3e5_colab/`
- `/MyDrive/Clothes_Identifier_V3_BCD/B_validation_multilabel_probs.json`
- `/MyDrive/Clothes_Identifier_V3_BCD/B_crossfit_thresholds.json`
- `/MyDrive/Clothes_Identifier_V3_BCD/v3_abcd_summary_bundle.json`
