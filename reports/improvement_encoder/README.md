# ENCODER Deneyi Raporu (ConvNeXt V2 Tiny vs Final B ResNet50)

ResNet50 yerine `timm/convnextv2_tiny.fcmae_ft_in1k` + `Linear(768, 2048)` boyut adaptörü denendi (attention veya GradNorm eklenmedi). Aynı **10.169** eğitim fotoğrafı, sabit **300** validation ve donmuş Final B kırpımları kullanıldı; dedektör, test ve ücretli API çalıştırılmadı.

## Ortam ve Eğitim Özeti

- **Kod / Veri:** `31980f0a4b1df9b0a77f5a7caa6c15dd475902c1` / `85317e74487cf5c55961223a07f2b39b1c80110d`
- **Donanım:** Google Colab **NVIDIA L4 (22.03 GiB)**, `bfloat16`, `micro_batch=4`, `effective_batch=32`, `peak_vram=1.754 GiB`
- **Model:** `convnextv2_tiny.fcmae_ft_in1k` (`timm 1.0.15`, `29,627,867` parametre; baseline 384px bilinear padding korundu, checkpoint önerisi 224px/288px bicubic crop)
- **Epoch ve Süre:** 13 epoch tamamlandı (**en iyi epoch 8**), `3224.4 sn` (≈ 53,7 dk; Final B: 35,7 dk).

## Sonuç Karşılaştırması (300 Validation Fotoğrafı)

| Model | Macro-F1 | Tür Doğruluğu | Tüm Bilinen Ayrık Tam Eşleşme | RGB MAE ↓ | Color-Presence F1 |
|---|---:|---:|---:|---:|---:|
| **Final B (ResNet50)** | **0.686401** | **78.00%** | **34.00%** | **32.767** | **0.8000** |
| ENCODER (ConvNeXt V2 Tiny) | 0.672538 | 77.00% | 30.33% | 34.489 | 0.7860 |
| **Fark (Encoder − Final B)** | **-0.013863** | -1.00% | -3.67% | +1.722 | -0.0140 |

## Değerlendirme (Olumsuz Sonuç)

- **Hipotez desteklenmedi:** ConvNeXt V2 Tiny, aynı 384px padding ön işlemesi ve V3 hiperparametreleriyle Final B ResNet50’nin **0.0139 Macro-F1** gerisinde kaldı, RGB MAE kötüleşti (`+1.722`) ve eğitim süresi ~%50 uzadı.
- **Özellik bazında:** Yalnızca 3 özellik iyileşti (`sleeve_length +0.0960`, `waist_closure +0.0637`, `pattern +0.0085`); 9 özellik geriledi (`pleats -0.0873`, `hood -0.0694`, `neckline_shape -0.0400`, `leg_shape -0.0384`, `trouser_length -0.0274`, `fabric_appearance -0.0260`, `collar_shape -0.0249`, `garment_type -0.0116`, `decoration -0.0095`).
- **Sunum kırılımı:** `flat_lay` (`0.7756`) yükselirken, ana zorluk alanı olan `model` (`0.6338`, Final B: `0.6746`) belirgin biçimde düştü.

## Paketler ve Drive Konumu

Büyük dosyalar Git’e eklenmedi; tüm çıktılar Google Drive `/MyDrive/CS423/improvements/encoder_seed423_v1/` altındadır:
- `encoder_small_results.zip`: `2,274,593` bayt, SHA-256 `04ad60e38d5ef91fe82099cd2ab76e9c66982c4acf419b9558a27e9f2759075c`
- `encoder_full_handoff.zip`: `120,427,245` bayt, SHA-256 `5d8bc7a3dc33b15b36d2f9e9bc43b32afd34388ad90092bd4c7352eacc3db77f`
- *(Ömer’in erişimi için `CS423/improvements` klasörünün Drive paylaşım bağlantısı kullanıcı tarafından eklenecektir.)*
