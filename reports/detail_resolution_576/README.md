# 576px Ayrıntı Çözünürlüğü Deneyi Raporu (`detail_resolution_576` vs Final B)

Yalnızca giriş çözünürlüğü `384px`’ten `576px`’e çıkarıldı; Final B’nin orijinal ResNet50 mimarisi, global pooling, attribute head’leri, V3 kaybı, sınıf ağırlıkları, yatay çevirme dışındaki augmentation yokluğu, `seed=423` ve donmuş Final B kırpım kutuları birebir korundu. 576px görüntüler doğrudan orijinal ham fotoğraftan ve donmuş kutudan üretildi (384px’ten büyütülmedi). Test ve ücretli API çalıştırılmadı.

## Ortam ve Doğal Çözünürlük Bulgusu

- **Donanım / Ortam:** Google Colab **NVIDIA L4 (22.03 GiB)**, `bfloat16`, `micro_batch=4`, `effective_batch=32`, `peak_vram=1.537 GiB` (Final B ile birebir aynı donanım ve precision).
- **Epoch ve Süre:** 23 epoch tamamlandı (**en iyi epoch 18**, `patience=5`), `4586.6 sn` (≈ 76,4 dk; Final B: 35,7 dk).
- **Doğal kırpım çözünürlüğü (`native_resolution_stats.json`):** `10,169` eğitim ve `300` validation kırpımının **%0’ı (`0 / 10,469`)** 576px için doğal uzun kenara (`>= 576px`) sahiptir (medyan uzun kenar eğitimde `404px`, validation’da `427px`; kısa kenar `301px` / `318px`). Yani 576px kazanımı 576px üstü yeni ham pikselden değil, 384px küçültmede kaybolan 404–427px doğal ayrıntının korunması ve ResNet50 `layer4` öznitelik haritasının `12×12` yerine `18×18` ızgarada çalışmasından gelmektedir.

## Sonuç Karşılaştırması (300 Validation Fotoğrafı)

| Model | Çözünürlük | Epoch (En iyi) | Süre | Macro-F1 | Tür Doğr. | Tam Eşleşme | RGB MAE ↓ | Color F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Final B (ResNet50) | 384px | 13 (8) | 35,7 dk | 0.686401 | **78.00%** | **34.00%** | 32.767 | **0.8000** |
| **Detail 576 (ResNet50)** | **576px** | 23 (18) | 76,4 dk | **0.691128** | 76.33% | 30.67% | **31.275** | 0.7978 |
| **Fark (576 − 384)** | — | — | +40,7 dk | **+0.004727** | -1.67% | -3.33% | **-1.492** | -0.0022 |

## Hipotez Değerlendirmesi

- **Ana hipotez güçlü biçimde desteklendi:**
  - **`fabric_appearance`:** `0.4229 → 0.5152` (**`+0.0923`** sıçrama)
  - **`decoration`:** `0.4552 → 0.5132` (**`+0.0580`** sıçrama)
  - **Toplam Macro-F1:** `0.686401 → 0.691128` (**`+0.004727`**, projedeki en yüksek validation Macro-F1) ve **RGB MAE `-1.492`** (`32.767 → 31.275`) iyileşti.
  - Diğer artışlar: `trouser_length` (`+0.0678`), `sleeve_length` (`+0.0437`), `waist_closure` (`+0.0344`), `collar_shape` (`+0.0209`), `pattern` (`+0.0060`), `hood` (`1.0000` korundu).
- **Ödünleşimler (olumsuz yanlar):** `neckline_shape` (`-0.1250`), `pleats` (`-0.0802`), `leg_shape` (`-0.0452`) ve `garment_type` (`-0.0161`; tür doğruluğu `%78.00 → %76.33`, tam eşleşme `%34.00 → %30.67`) geriledi; eğitim süresi 2,1× uzadı.

## Drive Konumu ve Açık Eksik

- **Drive klasörü:** `/MyDrive/CS423/improvements/detail_resolution_576_seed423_v1/` (`best.pt`, `last.pt`, `run.json`, `history.json`, `training_summary.json`, `hardware.json`, `native_resolution_stats.json`, `validation_metrics.json`, `validation_predictions.json`, `comparison.csv`, `feature_comparison.csv`).
- **Açık eksik:** `validate` adımının son kısmında Final B `validation_predictions.json` şema farkı (`KeyError: 'categorical'`) nedeniyle `detail_class_metrics.csv`, `fixed_vs_broken.json` ve `detail_576_small_results.zip` üretilmedi; ancak her iki modelin `validation_predictions.json` dosyaları Drive’da hazır olduğundan yeniden eğitim yapmadan birkaç saniyede üretilebilir.
