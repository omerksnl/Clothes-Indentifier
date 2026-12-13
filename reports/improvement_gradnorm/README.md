# GRADNORM Deneyi Raporu (ResNet50 + GradNorm vs Final B)

Orijinal ResNet50 ve global pooling korunarak 12 özellik görevinin kayıpları GradNorm ile dengelendi (encoder veya attention değişimi eklenmedi; yardımcı kayıp katsayıları sabit kaldı). Aynı **10.169** eğitim fotoğrafı, sabit **300** validation ve donmuş Final B kırpımları kullanıldı; test ve ücretli API çalıştırılmadı.

## Ortam ve Eğitim Özeti

- **Kod / Veri:** `58a2b9539d5bab14f8e07099c23134bce34432d8` / `85317e74487cf5c55961223a07f2b39b1c80110d`
- **Donanım:** Google Colab **NVIDIA L4 (22.03 GiB)**, `bfloat16`, `micro_batch=4`, `effective_batch=32`, `peak_vram=0.984 GiB`
- **Epoch ve Süre:** 13 epoch tamamlandı (**en iyi epoch 8**), `2460.8 sn` (≈ 41,0 dk; Final B: 35,7 dk).

## Sonuç Karşılaştırması (300 Validation Fotoğrafı)

| Model | Macro-F1 | Tür Doğruluğu | Tüm Bilinen Ayrık Tam Eşleşme | RGB MAE ↓ | Color-Presence F1 |
|---|---:|---:|---:|---:|---:|
| **Final B (ResNet50)** | **0.686401** | 78.00% | **34.00%** | **32.767** | **0.8000** |
| GRADNORM (ResNet50 + GradNorm) | 0.669136 | **78.33%** | 33.33% | 32.976 | 0.7983 |
| **Fark (GradNorm − Final B)** | **-0.017264** | +0.33% | -0.67% | +0.209 | -0.0017 |

## Görev Ağırlıkları ve Gradient Norm Gelişimi (Olumsuz Sonuç Analizi)

- **Hipotez desteklenmedi:** Toplam Macro-F1 `-0.0173` geriledi. Tür doğruluğu (`+0.33%`), `fabric_appearance` (`+0.0205`) ve `pattern` (`+0.0119`) hafif iyileşse de 5 özellik belirgin düştü (`trouser_length -0.0636`, `collar_shape -0.0561`, `sleeve_length -0.0473`, `leg_shape -0.0421`, `neckline_shape -0.0376`).
- **Ağırlık kayması (`history.json`):** İlk 2 warmup epoch’unda GradNorm devre dışıydı; 3. epoch’ta tüm 12 görev ağırlığı `1.00` iken `decoration` (multilabel BCE) çok küçük gradient normuyla (`0.498`, kategorik görevler `1.5–3.7`) başladı.
- **8. epoch (en iyi) → 13. epoch (son):** GradNorm, `decoration` ağırlığını **`1.00 → 2.31 → 3.30`** seviyesine yükseltti; buna karşılık `collar_shape` (`1.00 → 0.53 → 0.47`), `sleeve_length` (`1.00 → 0.55 → 0.53`), `leg_shape` (`1.00 → 0.72 → 0.64`) ve `trouser_length` (`1.00 → 0.77 → 0.64`) ağırlıklarını bastırdı. Bu dengesizlik, `decoration`’da kazanç sağlamadan (`-0.0017`) bastırılan kategorik özelliklerin F1’ini düşürdü.

## Paketler ve Drive Konumu

Büyük dosyalar Git’e eklenmedi; tüm çıktılar Google Drive `/MyDrive/CS423/improvements/gradnorm_seed423_v1/` altındadır:
- `gradnorm_small_results.zip`: `3,894,637` bayt, SHA-256 `068b7ae52d66026810235903ffaaf0d1c3d95d63512ff58a7ed63c85a58706b5`
- `gradnorm_full_handoff.zip`: `100,435,889` bayt, SHA-256 `dcd5c2317495b968b938ae19f603267a035eb19ccd4e2b32e7238821054d4972`
