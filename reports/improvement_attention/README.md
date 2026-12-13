# ATTENTION Deneyi Raporu (ResNet50 + Spatial Attention vs Final B)

Orijinal ResNet50 üzerine özelliklere özel spatial attention başlıkları eklendi (encoder değişimi veya GradNorm kullanılmadı). Aynı **10.169** eğitim fotoğrafı, sabit **300** validation ve donmuş Final B kırpımları kullanıldı; dedektör, test ve ücretli API çalıştırılmadı.

## Ortam ve Eğitim Özeti

- **Kod / Veri:** `8ea8ce81a061fc26683c3cc21e6e4f31d86bce5b` / `85317e74487cf5c55961223a07f2b39b1c80110d`
- **Donanım:** Google Colab **NVIDIA L4 (22.03 GiB)**, `bfloat16`, `micro_batch=4`, `effective_batch=32`, `peak_vram=0.927 GiB`
- **Epoch ve Süre:** 15 epoch tamamlandı, `2488.1 sn` (≈ 41,5 dk; Final B: 35,7 dk).

## Sonuç Karşılaştırması (300 Validation Fotoğrafı)

| Model | Macro-F1 | Tür Doğruluğu | Tüm Bilinen Ayrık Tam Eşleşme | RGB MAE ↓ | Color-Presence F1 |
|---|---:|---:|---:|---:|---:|
| **Final B (ResNet50)** | **0.686401** | **78.00%** | **34.00%** | 32.767 | **0.8000** |
| ATTENTION (Spatial Attention) | 0.675085 | 76.33% | 32.67% | **30.208** | 0.7838 |
| **Fark (Attention − Final B)** | **-0.011315** | -1.67% | -1.33% | **-2.559** | -0.0162 |

## Özellik ve Attention Haritası Değerlendirmesi

- **Genel sonuç (karma / toplam F1 olumsuz):** Toplam Macro-F1 `-0.0113` geriledi; ancak **RGB MAE `-2.559` belirgin biçimde iyileşti** (`32.767 → 30.208`).
- **Süsleme (`decoration`) ve paça (`leg_shape`):** Yerel odak gerektiren `decoration` **`+0.0486`** (`0.4552 → 0.5038`), `collar_shape` `+0.0219`, `waist_closure` `+0.0110` ve `leg_shape` `+0.0102` (`0.5519 → 0.5621`) iyileşti.
- **Doku (`fabric_appearance`) düşüşü:** Global kumaş dokusu gerektiren `fabric_appearance` **`-0.1141`** (`0.4229 → 0.3089`) sert düştü; toplam F1 kaybının ana kaynağı budur. `neckline_shape` (`-0.0507`) ve `pleats` (`-0.0339`) de geriledi.
- **Attention haritaları (`attention_gallery/`):** 12 örnek fotoğraf (`lcw_s6e136z8_3f41dd92a1`, `lcw_w5ga79z8_3bc66fbea3`, `lcw_w6ea97z8_54b396e176`, `lcw_w6hh68z8_5abb791383`, `lcw_w6jp71z8_077a72a87c`, `lcw_w6js76z8_04a0bc9f6b`, `lcw_w6o739z8_407dcde262`, `lcw_w6y366z8_17e08a008a`, `lcw_w6y754z8_3d6000a077`, `mango_37025979_3b7bdf9d90`, `mango_37051437_489ee82c66`, `mango_37081454_17c5a06cd7`) için katman haritaları üretildi. Haritalar kesin nedensel açıklama değil, nitel teşhis aracıdır.

## Paketler ve Drive Konumu

Büyük dosyalar Git’e eklenmedi; tüm çıktılar Google Drive `/MyDrive/CS423/improvements/attention_seed423_v1/` altındadır:
- `attention_small_results.zip`: `3,344,204` bayt, SHA-256 `6ea451157c927c29e62b5b8c06f76931c4d4603e410a7d3c413608df0931eb7d`
- `attention_full_handoff.zip`: `99,998,803` bayt, SHA-256 `ab851987661b772dc8948e01469545979442c0e953231cc2582c26413edbd96e`
- `best.pt`: `95,226,391` bayt
