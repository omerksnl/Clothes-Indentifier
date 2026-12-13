# Final B Renk İyileştirme Raporu (`color_improvement`)

Dondurulmuş Final B (`final_B_reviewed_v1`, seed 423) ResNet50 encoder'ı ve dondurulmuş 13 renk dışı başlık üzerinde yalnızca renk dalı (`rgb` + `present`) geliştirildi. Validation RGB MAE **`32.7669 → 20.1044`** (**`-12.6625` puan / `%38.6` azalma**) düştü; tüm renk dışı tahminlerde **`0` fark** korundu (`selection_macro_f1 = 0.686401`, tür doğruluğu `78.00%`, exact `34.00%`). Test kümesi, ücretli API, validation/test etiket veya kırpım değişikliği kullanılmadı.

---

## 1. Başlangıç Hata Analizi ve Kod Denetimi

### Kod ve Ön İşleme Denetimi
- **Hedef kodlama (`src/training/experiment_data.py`):** En fazla 3 öncelik sırası (`priority 1..3`, kesintisiz), RGB `[0, 1]` ölçeğinde (`x / 255`), `present` ikili maskesi ve `color_known` bayrağı tutarlı.
- **Eğitim–demo ön işleme tutarlılığı (`experiment_models.py` vs `app/inference.py`):** Her ikisi de `ImageOps.exif_transpose -> RGB -> ImageOps.pad(384, BILINEAR, (245,245,245)) -> ImageNet mean/std` kullanıyor; uyumsuzluk yok.
- **Loss / Metrik uyumsuzluğu (`training_v3.py` vs `experiment_metrics.py`):**
  - Değerlendirme metriği bilinen tüm renk yuvaları üzerinde sıralamaya duyarlı **L1 (MAE, `0–255`)**.
  - Final B eğitiminde `F.smooth_l1_loss(..., beta=1.0)` kullanılmış; `[0, 1]` aralığında `|e| <= 1` olduğundan bu terim **saf `0.5 * MSE`** gibi davranmış ve toplam loss içinde yalnızca `0.25 / 12` ağırlık almış.
- **Küresel ortalama havuzlama (`AttributeModel`):** Tüm renk yuvaları aynı `2048`-boyutlu küresel `layer4` vektörünü kullanıyor; arka plan/ten/diğer kıyafetler ile çok renkli şeritler tek vektörde karışıyor.

### Final B Validation Hata Kaynakları (300 fotoğraf, 525 renk yuvası)
- **Ton (parlaklık) sıkıştırması:** Fotoğraf bazlı ortalama MAE `32.05`, saf parlaklık kayması çıkarıldığında kalan kromatiklik MAE yalnızca **`6.51`**. Açık tonlarda (`ref_lum > 185`) ortalama sapma `-34.0`, orta tonlarda `-20.3` (koyu yöne / griye çökme).
- **Çok renkli / desenli çökme ve sıralama:** Tek renkli `29.72`, 2 renkli `33.84` (sıra-bağımsız permütasyon farkı `2.44`), 3 renkli `33.58` (sıra farkı `2.83`). Çizgili/desenli ürünlerde (`mango_37024116_4c2e0f8fe5`, `lcw_w6u999z8_407400b65e`) iki slot da orta griye çöküyor.
- **Model üzeri arka plan / diğer kıyafet karışımı:** `model` sunumu `36.25` vs `flat_lay` `24.75` ve `product_only` `27.48`.
- **Dondurulmuş yanlış hedef kırpımları ve referans noktası:** En kötü 13 validation örneğinin 10'u donmuş kırpımın başka kıyafeti seçmesi (`sweatpants` yerine `sweatshirt`, `shirt` yerine `trousers`), 1'i (`lcw_w6ec77z8_2c6c77dd0a`) kol tenine düşen referans noktası.
- **Eğitim verisi onarımları:** `data/inceleme/color_leg_20261213/README.md` kapsamında doğrulanan yalnızca **18 renk etiketi düzeltmesi** (`apply_training_patch.py --features color`, SHA-256 `f8484986...`) ve ayrı deneyde **257 eğitim kırpımı onarımı** (`apply_training_crop_revision.py`, proof digest `c626d42f...`) kullanıldı. Paça düzeltmelerine ve ana etiketlere dokunulmadı.

Görsel hata galerisi: [gallery/index.html](gallery/index.html) ([Final B Top 1–12](gallery/baseline_error_01_12.jpg), [Final B Top 13–24](gallery/baseline_error_13_24.jpg)).

---

## 2. Kontrollü Deney Sonuçları (Aynı Sabit 300 Validation)

Kod: [src/training/color_improvement.py](../../src/training/color_improvement.py) (`cf909079a`), Notebook: [notebooks/Training_Colab_Color_Improvement.ipynb](../../notebooks/Training_Colab_Color_Improvement.ipynb).
Sabitler: veri commit `85317e74487cf5c55961223a07f2b39b1c80110d`, heldout imza `6a140e2f...`, `seed=423`, `effective_batch=32`, `weight_decay=1e-4`, `head_lr=1e-3`, eşik `0.5`.

| Koşu (`tag`) | Renk Dalı / Loss | Eğitim Verisi | GPU / Precision / Micro-batch | En İyi Epoch | Süre (sn) | RGB MAE ↓ | Fark (vs Final B) | Color-Presence F1 | Macro-F1 | Renk Dışı Fark (vs L4 Final B) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `final_B_baseline` (kayıtlı L4) | Linear / V3 SmoothL1 | Orijinal (10.169) | L4 / BF16 / 4 | 8 | 2140.1 | `32.7669` | `0.0000` | `0.8000` | `0.686401` | `0` |
| `final_B_baseline` (T4 replay) | Linear / V3 SmoothL1 | Orijinal (10.169) | T4 / FP16 / 4 | 8 | — | `32.7622` | `-0.0047` | `0.8000` | `0.686874` | `4`* |
| `ctrl_linear_orig` | Linear / V3 SmoothL1 (dondurulmuş) | Orijinal | T4 / FP16 / 4 | 3 | 1255.3 | `30.7405` | `-2.0264` | `0.7914` | `0.686874` | `4`* (`0` vs T4) |
| `ctrl_linear_label18` | Linear / V3 SmoothL1 (dondurulmuş) | +18 renk etiketi | T4 / FP16 / 4 | 12 | 2520.3 | `30.6566` | `-2.1103` | `0.7943` | `0.686874` | `4`* (`0` vs T4) |
| `ctrl_linear_label18_crop257_v2` | Linear / V3 SmoothL1 (dondurulmuş) | +18 renk + 257 kırpım | L4 / BF16 / 8 | 2 | 618.5 | `30.5938` | `-2.1731` | `0.7978` | `0.686401` | **`0`** |
| **`arch_spatial_rgb_label18`** | **`SpatialRGBColorBranch` + L1** | **+18 renk etiketi** | **L4 / BF16 / 8** | **7** | **1119.4** | **`20.1044`** | **`-12.6625`** | `0.7918` | **`0.686401`** | **`0`** |
| `arch_spatial_rgb_label18_crop257` | `SpatialRGBColorBranch` + L1 | +18 renk + 257 kırpım | L4 / BF16 / 8 | 6 | 1038.0 | `21.5827` | `-11.1841` | `0.7991` | `0.686401` | **`0`** |

*\*T4 koşularındaki 4 sınır tahmin farkı, aynı `best.pt` dosyasının T4 vs L4 CUDA kayan nokta farkından kaynaklanmaktadır (`baseline_reproduction.json` ile 0 fark). L4 üzerindeki tüm koşularda kayıtlı Final B ile **tam 0 fark** vardır.*

### Yeni Mimari Özeti (`SpatialRGBColorBranch`)
- Yalnız görüntü girdisi kullanır (ek dedektör/segmentasyon yok; `1,612,426` eğitilebilir parametre).
- Dondurulmuş `layer4` uzamsal öznitelik haritası (`2048×12×12`) üzerinden her renk yuvası için ayrı uzamsal attention haritası (`3 RGB + 1 presence`) üretir (`AttentionModel`'in `-2.56` kazancından esinlenerek yalnızca renk dalına uyarlandı).
- Attention haritalarıyla hem `layer4` anlamsal özniteliklerini hem de 12×12 ölçeğine indirilmiş ham girdi RGB ortalama/standart sapmasını havuzlar; sıfır-başlatmalı residual MLP ile `logit(attended_rgb)` üzerine düzeltme ekler ve doğrudan **L1 loss** ile eğitilir.

### Olumsuz / Karma Bulgular (Açık Raporlama)
1. **257 eğitim kırpımı onarımı (`reviewed_257`):** Lineer kontrol koşusunda çok küçük kazanç sağlasa da (`30.657 → 30.594`, `-0.063`), `SpatialRGBColorBranch` ile **`20.104 → 21.583` (`+1.478` gerileme)** verdi (`presence_f1` ise `0.7918 → 0.7991` hafifçe arttı). Tam fotoğraf fallback'leri arka plan ve diğer kıyafetleri geri getirdiği için uzamsal RGB attention eğitiminde gürültü oluşturdu. Bu nedenle seçilen en iyi model **`arch_spatial_rgb_label18`** oldu.
2. **Color-Presence F1:** `0.8000 → 0.7918` (`-0.0082`) hafif geriledi; `arch_spatial_rgb_label18_crop257` ise `0.7991` ile baseline'a neredeyse eşit kaldı.

---

## 3. Alt Grup ve Eşleştirilmiş Hata Analizi (`arch_spatial_rgb_label18` vs Final B)

Tam tablo: [subgroup_color_comparison.csv](subgroup_color_comparison.csv) ve fotoğraf bazlı farklar: [paired_color_errors.csv](paired_color_errors.csv).

- **Fotoğraf bazlı eşleştirilmiş farklar (300 fotoğraf):** **232 iyileşti (`delta < -0.5`)**, 13 değişmedi, 55 kötüleşti.
- **Medyan fotoğraf MAE:** `20.11 → 8.11` (`-12.00`); **P90 MAE:** `68.51 → 47.14` (`-21.37`).
- **Öncelik sırasına göre:** Rank 1: `29.39 → 18.27` (`-11.12`), Rank 2: `37.71 → 23.80` (`-13.91`), Rank 3: `35.82 → 18.38` (`-17.44`).
- **Ton (parlaklık) kırılımı:** Koyu (`<65`): `21.81 → 11.26`, Orta (`65–185`): `35.80 → 23.88` (sapma `-18.9 → +3.4`), Açık (`>185`): `46.99 → 30.43` (sapma `-40.3 → -24.1`).

| Kırılım | Alt Grup | Fotoğraf | Yuv. | Final B MAE | Yeni MAE | Fark | İyileşen / Kötüleşen |
|---|---|---:|---:|---:|---:|---:|---:|
| **Genel** | `all` | 300 | 525 | 32.77 | **20.10** | **-12.66** | 232 / 55 |
| **Ürün Türü** | `tshirt` | 50 | 90 | 30.00 | **13.31** | **-16.69** | 42 / 8 |
| | `trousers` | 50 | 78 | 26.95 | **11.74** | **-15.21** | 42 / 8 |
| | `sweatshirt` | 50 | 83 | 37.72 | **22.58** | **-15.14** | 43 / 5 |
| | `sweater` | 50 | 93 | 35.25 | **21.08** | **-14.18** | 39 / 8 |
| | `shirt` | 50 | 98 | 40.63 | **31.61** | **-9.03** | 32 / 14 |
| | `sweatpants` | 50 | 83 | 24.20 | **18.19** | **-6.01** | 34 / 12 |
| **Sunum** | `flat_lay` | 46 | 108 | 24.75 | **6.59** | **-18.16** | **44 / 0** |
| | `product_only` | 55 | 67 | 27.48 | **16.04** | **-11.44** | 44 / 8 |
| | `model` | 199 | 350 | 36.25 | **25.05** | **-11.20** | 144 / 47 |
| **Renk Sayısı** | `multi_color` | 173 | 398 | 33.74 | **20.29** | **-13.44** | 140 / 28 |
| | `single_color` | 127 | 127 | 29.72 | **19.51** | **-10.21** | 92 / 27 |
| **Kaynak** | `lcw` | 215 | 378 | 31.79 | **18.98** | **-12.81** | 169 / 38 |
| | `mango` | 85 | 147 | 35.28 | **22.99** | **-12.29** | 63 / 17 |

---

## 4. Görsel Galeri ve Kısa Sonuç

- **En büyük iyileşmeler:** [gallery/improved_top12.jpg](gallery/improved_top12.jpg)
- **Kalan en büyük hatalar:** [gallery/remaining_failures_top12.jpg](gallery/remaining_failures_top12.jpg)
- **Hangi hata azaldı?** Açık/orta tonlardaki griye çökme, model üzeri arka plan/diğer kıyafet kaynaklı renk karışımı ve çizgili/çok renkli ürünlerde slot ortalaması belirgin biçimde azaldı (`flat_lay` MAE `6.59`'a, medyan fotoğraf MAE `8.11`'e indi).
- **Hangi hata kaldı?** Kalan en büyük 12 hatanın 10'u donmuş kırpımın yanlış kıyafeti seçmesi (`shirt` referansına `trousers` kırpımı vb.), 1'i referans noktasının tene düşmesi (`lcw_w6ec77z8_2c6c77dd0a`), 1'i de çok renkli öncelik sırası tersliği (`lcw_w6fk43z8_457cb46332`). Kırpım yönlendirmesi iyileştirilmeden bu üst sınır aşılamaz.

---

## 5. Ortam, Veri İmzaları ve Ağırlık Envanteri

- **Ortam (`arch_spatial_rgb_label18`):** Google Colab **NVIDIA L4 (22.03 GiB)**, `bfloat16`, `micro_batch=8`, `effective_batch=32`, `peak_vram=0.90 GiB`, `epochs_completed=12`, **en iyi epoch 7**, toplam süre `1119.4 sn` (≈ 18.7 dk).
- **Paketler:** `torch 2.14.1+cu130`, `torchvision 0.29.1+cu130`, `numpy 2.4.6`, `Pillow 12.0.0`, `scikit-learn 1.6.1`, `Python 3.13.18` (Final B ile birebir aynı).
- **Veri imzaları (`arch_spatial_rgb_label18`):**
  - `baseline_manifest_sha256`: `b632f62abec0ac4cee8ad4e9b135e6b69dfadba1475c6423a5999fbcaa825bbd`
  - `patched_manifest_sha256` (18 renk): `f8484986210dd428e2e1dcef611ec42649919bb7583796c50a37a80ff939c43a`
  - `derived_input_manifest_sha256`: `3855203bf8018e38c58242958f2683fae8bc711eb4e9c5849b799a3e5b64176e`
  - `derived_dataset_sha256`: `cb30256ebf08ab4c03fb1ff107ee2d30c0bc33bad586c58fcc8fe4511e8222d5`
- **Büyük ağırlıklar Git'e eklenmedi; Google Drive paketleri:**
  - [Drive klasörü (`CS423_color_improvement`)](https://drive.google.com/drive/folders/1MRKjA7idRjUN8pREs4N1TTVbMPoVfIcf)
  - [En iyi model tam paketi (`arch_spatial_rgb_label18_full_handoff.zip`)](https://drive.google.com/file/d/1CjqS_sRHT_hy9Q_ju2xWOiphJ8ntVf7T/view) — `94,405,464` bayt, SHA-256: `760b264843aba4357854f0c16215a818107a92b9d1b8b593fb8fefbdf0a7c757`
  - `arch_spatial_rgb_label18/best.pt` — `101,560,903` bayt, SHA-256: `93570abb1482f3e9d2d02f6e422709bf9df110fcfda0c6bd89b7d78234f579ec`
  - [Küçük sonuçlar ZIP (`color_improvement_small_results.zip`)](https://drive.google.com/file/d/1TNZzXKXpE6o_GDC_PLvt-zenPn1x58X3/view) — `272,534` bayt, SHA-256: `78c505d768ea2d7b84801789ba47c7ce70352546c83bf81fb8c29e3a5be7a36f`
  - Dosya envanteri: [handoff_inventory.csv](handoff_inventory.csv)
- Demo varsayılan modeli, `deliverables/` sunum/rapor dosyaları ve paça görevi dosyaları değiştirilmedi.
