# Final B Paça Biçimi İyileştirme Raporu (`leg_shape_improvement`)

Dondurulmuş Final B (`final_B_reviewed_v1`, seed 423) ResNet50 encoder'ı ve dondurulmuş 14 paça dışı başlık üzerinde yalnızca `leg_shape` dalı geliştirildi. Aynı sabit 300 validation fotoğrafı (80 bilinen `leg_shape`) üzerinde **`leg_shape` macro-F1 `0.551897 → 0.580007` (`+0.028110`)**, doğruluk **`63.75% → 67.50%`** (`51/80 → 54/80`) yükseldi; toplam `selection_macro_f1` **`0.686401 → 0.688743` (`+0.002343`)** oldu. **Hiçbir paça sınıfında F1 gerilemesi yaşanmadı** ve paça dışındaki tüm 11 ayrık özellik ile `applicability` tahminlerinde **`0` fark** korundu (`color_presence_f1 = 0.800000`, `rgb_mae = 32.7665` vs `32.7669`). Test kümesi, ücretli API, validation/test etiket veya kırpım değişikliği kullanılmadı.

---

## 1. Veri, Sınıf Dağılımı ve Hata İncelemesi

### Eğitim Verisi Paça Dağılımı ve Kullanılabilirlik (10.169 Eğitim Fotoğrafı)
Doğrulanmış `data/inceleme/color_leg_20261213/README.md` incelemesi kapsamında **yalnız 41 paça etiketi düzeltmesi** (`apply_training_patch.py --features leg_shape`, SHA-256 `31d57a9e9bf434587cfddaccccd047d0dcbb9462f3fcc68ec2d5718395901cae`) kullanıldı; ana etiketler değiştirilmedi.

- **41 paça düzeltmesinin içeriği:** `34` `tapered → cuffed`, `1` `straight → cuffed`, `3` `wide → not_visible`, `1` `straight → not_visible`, `1` `unknown → not_visible`, `1` `tapered → unknown`.
- **257 eğitim kırpımı onarımının (`training_crop_revision.json`) paça örtüşmesi:** 257 onarılmış kırpımın **140'ı alt giyim** (`trousers: 114`, `sweatpants: 26`), bunların **133'ü bilinen `leg_shape`** (`straight: 47`, `wide: 36`, `tapered: 31`, `flared: 16`, `cuffed: 2`, `barrel: 1`; kalan `unknown: 4`, `not_visible: 3`). Yanlış/eksik otomatik kırpımların tam kaynak fotoğrafa dönmesi doğrudan alt giyim paça gözetimini onarmaktadır.

| `leg_shape` Durumu / Sınıfı | Baseline (`85317e744`) | Düzeltilmiş (`leg_41`) | Fark | Validation (300) |
|---|---:|---:|---:|---:|
| `straight` | 831 | 829 | -2 | 31 |
| `wide` | 714 | 711 | -3 | 21 |
| `tapered` | 548 | 513 | -35 | 14 |
| `cuffed` | 317 | 352 | +35 | 11 |
| `flared` | 197 | 197 | 0 | 2 |
| `barrel` | 63 | 63 | 0 | 1 |
| `other` | 0 | 0 | 0 | 0 |
| **Toplam Bilinen (`known`)** | **2.670** | **2.665** | **-5** | **80** |
| `not_visible` | 234 | 239 | +5 | 20 |
| `unknown` | 23 | 23 | 0 | 0 |
| `not_applicable` | 7.242 | 7.242 | 0 | 200 |

### Final B Validation Hata İncelemesi (80 Bilinen Paça: 51 Doğru, 29 Hata)
Tüm 80 validation paça fotoğrafı görsel olarak incelendi (elle yapılan audit işaretleri yalnızca analizde kullanıldı; validation etiketlerine dokunulmadı):

1. **Üst-beden kırpım yönlendirme / `abstain` tavanı (10/29 hata = `%34.5`):** Tamamı `model` sunumunda (`lcw: 8`, `mango: 2`; `sweatpants: 7`, `trousers: 3`). Orijinal fotoğrafta paçanın tamamı görünmesine karşın donmuş otomatik kırpım üst kıyafeti seçmiş (6/10) veya `fallback` sonrası donmuş `garment_type`/`applicability` başlığı üst giyim tahmin edip `leg_shape` için `abstain` üretmiştir (4/10). Dondurulmuş encoder ve paça dışı çıkışlar altında bu 10 hata yapısal olarak sabittir.
2. **Düz–daralan–geniş karışması (12/19 non-abstain hata = `%63.2`):** `tapered → straight` (`6`), `straight → tapered` (`3`), `straight → wide` (`2`), `wide → straight` (`1`). Özellikle `lcw_s7av90z8_3415344111`, `lcw_w55291z8_6ed9e92f04`, `lcw_w6t120z8_15fa7c5ccd`, `mango_27001195_d348f5fa52` gibi paçanın tamamen göründüğü temiz örneklerde dahi Final B `straight` tahmin etmiştir.
3. **Manşet (`cuffed`) ve balon (`barrel`) sınırları (7/19 non-abstain hata):** `cuffed → straight` (`2`), `cuffed → tapered` (`1`), `tapered → cuffed` (`1`), `straight → cuffed` (`1`), `wide → barrel` (`1`), `barrel → cuffed` (`1`).
4. **Görsel belirsizlik vs açık model hatası (19 non-abstain hata içinde):** **12/19** açık model hatası (temiz görünür paçada yanlış sınıf), **7/19** yürüyüş pozu, ayakkabı üstünde birikme veya sınır silüet kaynaklı görsel olarak belirsiz örnek (`lcw_w6eh69z8_6eb94bc3c6`, `mango_37017901_3ee668b034`, `lcw_w5jy58z8_13b17c2b64`, `lcw_w6en63z8_0c5909b4b5`, `lcw_w68266z8_0ece758c90`, `lcw_w6ic66z8_9823aca4e5`, `mango_37061378_2168495048`). Validation içinde açık yanlış etiket saptanmadı.
5. **Kaynak / sunum yoğunlaşması:** Final B doğruluğu `product_only` `%88.2` (`15/17`), `flat_lay` `%73.3` (`11/15`), `model` `%52.1` (`25/48`, `10` abstain); `mango` `%72.0` (`18/25`), `lcw` `%60.0` (`33/55`). `trouser_length` (`cropped` `%62.5`, `full_length` `%63.9`) ayrı özellik olarak tutuldu ve paça başarısıyla karıştırılmadı.

---

## 2. Kontrollü Deney Sonuçları (Aynı Sabit 300 Validation / 80 Bilinen Paça)

Kod: [src/training/leg_shape_improvement.py](../../src/training/leg_shape_improvement.py) (`fac950d38`), Notebook: [notebooks/Training_Colab_Leg_Shape_Improvement.ipynb](../../notebooks/Training_Colab_Leg_Shape_Improvement.ipynb).
Sabitler: veri commit `85317e74487cf5c55961223a07f2b39b1c80110d`, heldout imza `6a140e2f...`, `seed=423`, `effective_batch=32`, `micro_batch=8`, **NVIDIA L4 (22.03 GiB) / `bfloat16`**, eşik `0.5`, yalnız `leg_shape` bilinen eğitim örnekleri (`2.670` / `2.665`). Veri onarımı ile mimari değişiklikler ayrı koşularda ölçüldü.

| Koşu (`tag`) | Paça Dalı / Loss | Eğitim Verisi | En İyi Epoch | Süre (sn) | `leg_shape` F1 | Fark | Doğruluk | `straight` F1 | `tapered` F1 | `wide` F1 | `cuffed` F1 | Toplam Macro-F1 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `final_B_baseline` (L4) | Linear / V3 CE | Orijinal | 8 | 2140.1 | `0.551897` | `0.000000` | `63.75%` | `0.6667` | `0.5000` | `0.8780` | `0.6000` | `0.686401` |
| `ctrl_linear_orig` | Linear / V3 CE (dondurulmuş) | Orijinal | 5 | 304.9 | `0.573538` | `+0.021641` | `66.25%` | `0.6667` | `0.5926` | `0.8837` | `0.6316` | `0.688204` |
| `ctrl_linear_leg41` | Linear / V3 CE (dondurulmuş) | +41 paça etiketi | 1 | 210.3 | `0.572073` | `+0.020176` | `66.25%` | `0.6667` | `0.6154` | `0.8837` | `0.6000` | `0.688082` |
| **`ctrl_linear_leg41_crop257`** | **Linear / V3 CE (dondurulmuş)** | **+41 paça + 257 kırpım** | **1** | **211.7** | **`0.580007`** | **`+0.028110`** | **`67.50%`** | **`0.6897`** | **`0.6400`** | **`0.8837`** | **`0.6000`** | **`0.688743`** |
| `head_mlp_leg41` | `GlobalMLPLegBranch` / `confusion_ce` | +41 paça etiketi | 1 | 216.2 | `0.571545` | `+0.019648` | `65.00%` | `0.6667` | `0.6667` | `0.8293` | `0.6000` | `0.688038` |
| `arch_regional_leg41` | `RegionalLegBranch` / `smooth_ce` | +41 paça etiketi | 2 | 248.9 | `0.573491` | `+0.021594` | `66.25%` | `0.7018` | `0.6154` | `0.8571` | `0.6000` | `0.688200` |
| `arch_regional_leg41_crop257` | `RegionalLegBranch` / `smooth_ce` | +41 paça + 257 kırpım | 2 | 248.5 | `0.562222` | `+0.010325` | `63.75%` | `0.6667` | `0.6400` | `0.8000` | `0.6000` | `0.687261` |

*Not: `flared` (`0.6667`, 1/1 non-abstain) ve `barrel` (`0.0000`, destek 1) tüm koşularda sabit kalmıştır. Tam tablo: [all_runs_summary.csv](all_runs_summary.csv).*

### Temel Bulgular ve Olumsuz / Karma Sonuçların Açık Raporu
1. **Veri onarımı + izole lineer başlık (`ctrl_linear_leg41_crop257`) en iyi genel dengeyi sağladı (`+0.0281`):**
   - Çoklu-görev gradyan rekabetini kaldırıp `leg_shape` başlığını izole eğitmek tek başına `+0.0216` kazandırdı (`ctrl_linear_orig`).
   - 41 paça düzeltmesi `tapered` F1'i `0.5926 → 0.6154` yukarı çekti; 257 eğitim kırpımı onarımının eklenmesi (`133` bilinen paça kaydı) `straight` (`0.6667 → 0.6897`), `tapered` (`0.5000 → 0.6400`) ve `wide` (`0.8780 → 0.8837`) sınıflarının üçünü birden yükseltti.
2. **Yüksek kapasiteli başlıklar (`GlobalMLPLegBranch`, `RegionalLegBranch`) ödünleşme üretti:**
   - `head_mlp_leg41` en yüksek `tapered` F1'i (`0.6667`) ve `arch_regional_leg41` en yüksek `straight` F1'i (`0.7018`) verse de her ikisi de `wide` F1'de düşüşe (`0.8780 → 0.8293` / `0.8571`) yol açtı; 2.665 eğitim örneğinde 1–2. epoch sonrası hızlı aşırı öğrenme gözlendi.
   - `arch_regional_leg41_crop257` (`0.5622`) geriledi: tam fotoğraf fallback'leri arka plan ve üst bedeni geri getirdiği için sabit dikey şerit / uzamsal havuzlamada gürültü oluşturdu (renk görevindeki `SpatialRGBColorBranch + crop257` bulgusuyla uyumlu).
   - Bu nedenle seçilen en iyi model **`ctrl_linear_leg41_crop257`** oldu.

---

## 3. Sınıf Bazlı Metrikler, Confusion Matrix ve Görünürlük Analizi (`ctrl_linear_leg41_crop257` vs Final B)

### Sınıf Bazlı Karşılaştırma ([leg_class_comparison.csv](leg_class_comparison.csv))

| Sınıf | Destek | Final B Prec | Final B Rec | Final B F1 | Yeni Prec | Yeni Rec | Yeni F1 | F1 Farkı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `straight` | 31 | 0.6897 | 0.6452 | 0.6667 | **0.7407** | 0.6452 | **0.6897** | **+0.0230** |
| `tapered` | 14 | 0.6000 | 0.4286 | 0.5000 | **0.7273** | **0.5714** | **0.6400** | **+0.1400** |
| `wide` | 21 | 0.9000 | 0.8571 | 0.8780 | 0.8636 | **0.9048** | **0.8837** | **+0.0057** |
| `cuffed` | 11 | 0.6667 | 0.5455 | 0.6000 | 0.6667 | 0.5455 | 0.6000 | 0.0000 |
| `flared` | 2 | 1.0000 | 0.5000 | 0.6667 | 1.0000 | 0.5000 | 0.6667 | 0.0000 |
| `barrel` | 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `other` | 0 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

### Confusion Matrix (`ctrl_linear_leg41_crop257`, [leg_confusion_matrix.csv](leg_confusion_matrix.csv))

| Gerçek \ Tahmin | `abstain` | `straight` | `tapered` | `wide` | `flared` | `barrel` | `cuffed` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `straight` (31) | 5 | **20** | 2 *(eski 3)* | 3 *(eski 2)* | 0 | 0 | 1 |
| `tapered` (14) | 1 | 4 *(eski 6)* | **8** *(eski 6)* | 0 | 0 | 0 | 1 |
| `wide` (21) | 1 | 1 | 0 | **19** *(eski 18)* | 0 | 0 *(eski 1)* | 0 |
| `flared` (2) | 1 | 0 | 0 | 0 | **1** | 0 | 0 |
| `barrel` (1) | 0 | 0 | 0 | 0 | 0 | **0** | 1 |
| `cuffed` (11) | 2 | 2 | 1 | 0 | 0 | 0 | **6** |

- **Düz–daralan hata değişimi:** `tapered → straight` **`6 → 4`** (`-2`), `straight → tapered` **`3 → 2`** (`-1`); toplam `straight ↔ tapered` karışması **`9 → 6` (`-%33.3`)** azaldı. Sampling modelindeki gibi `straight` recall kaybı (`20/31 → 16/31`) yaşanmadı (`20/31` korundu, precision `0.6897 → 0.7407` arttı).
- **Eşleştirilmiş değişim ([paired_leg_errors.csv](paired_leg_errors.csv)):** **4 iyileşti** (`mango_27001195_d348f5fa52` `tapered`, `lcw_w55291z8_6ed9e92f04` `tapered`, `mango_37061358_2dbdf696a2` `straight`, `mango_37061378_2168495048` `wide`), **1 bozuldu** (`lcw_s6rk55z8_0e384a7554`: `straight → wide`, `product_only`).

### Paça Görünürlüğüne Göre Hata Analizi (Yalnız Analiz Amaçlı Audit, [visibility_error_breakdown.csv](visibility_error_breakdown.csv))

| Görünürlük / Audit Grubu | Fotoğraf | Final B Doğru | Yeni Doğru | Final B Doğr. | Yeni Doğr. | İyileşen / Bozulan |
|---|---:|---:|---:|---:|---:|---:|
| `product_or_flatlay_clear` | 31 | 26 | 26 | 83.87% | 83.87% | 1 / 1 |
| `model_full_leg_clear` | 30 | 25 | **26** | 83.33% | **86.67%** | 1 / 0 |
| `shoe_pose_or_silhouette_borderline` | 9 | 0 | **2** | 0.00% | **22.22%** | 2 / 0 |
| `upper_body_routing_abstain` | 10 | 0 | 0 | 0.00% | 0.00% | 0 / 0 *(dondurulmuş)* |

### Paça Dışındaki Tahminlerin Korunması
- Paça dışındaki 11 ayrık özelliğin (`garment_type`, `neckline_shape`, `collar_shape`, `sleeve_length`, `pattern`, `hood`, `fabric_appearance`, `trouser_length`, `pleats`, `decoration`, `waist_closure`) tümünde **tam `0` tahmin farkı** ve `0.000000` F1 farkı doğrulanmıştır.
- `applicability` tahminlerinde **`0` fark**, `color_presence_f1 = 0.800000` (birebir aynı), `rgb_mae = 32.7665` vs kayıtlı L4 Final B `32.7669` (`-0.0004` batch-8/FP32 yuvarlama farkı; `ctrl_linear_orig` ile `ctrl_linear_leg41_crop257` arası maks RGB farkı `0.00e+00`).

---

## 4. Görsel Galeri ve Kalan Sorunlar

- **Görsel galeri:** [gallery/index.html](gallery/index.html)
  - [Önce/Sonra Değişen 5 Örnek](gallery/before_after_changes.jpg)
  - [Final B Non-Abstain Hataları (19 Örnek)](gallery/baseline_errors_non_abstain.jpg)
  - [Final B Abstain / Üst-Beden Yönlendirme Hataları (10 Örnek)](gallery/baseline_errors_abstain.jpg)
- **Neyin iyileştiği:** `flat_lay` doğruluğu `%73.3 → %86.7` (`+2`), `mango` `%72.0 → %84.0` (`+3`), `trousers` `%69.1 → %76.2` (`+3`), `tapered` F1 `+0.1400`, `straight` F1 `+0.0230`, `wide` F1 `+0.0057`.
- **Neyin kötüleştiği:** Tek bozulan örnek `product_only` grubunda `lcw_s6rk55z8_0e384a7554` (`straight → wide`), bu nedenle `product_only` doğruluğu `%88.2 → %82.4` (`15/17 → 14/17`) ve `wide` precision `0.900 → 0.864` hafifçe geriledi.
- **Kalan temel sorunlar:**
  1. **10 dondurulmuş `abstain` hatası** (tamamı `model` üst-beden yönlendirme/applicability hatası; dondurulmuş encoder ve kırpımlarla aşılamaz).
  2. **`sweatpants` (`22/38`, `%57.9`) ve `cuffed` (`6/11`) durgunluğu:** Kalan 4 `tapered → straight` hatasının 3'ü ve 2 `cuffed → straight` hatasının tamamı `lcw` eşofman/koyu tonlu model fotoğraflarıdır.
  3. **Düşük destekli sınıflar:** `barrel` (validation destek `1`, eğitim `63`) ve `flared` (destek `2`, `1`'i abstain).

---

## 5. Ortam, Veri İmzaları ve Ağırlık Envanteri

- **Donanım / Ortam (`ctrl_linear_leg41_crop257`):** Google Colab **NVIDIA L4 (22.03 GiB)**, `bfloat16`, `micro_batch=8`, `effective_batch=32`, `epochs_completed=9` (**en iyi epoch 1**, `patience=8`), toplam süre `211.7 sn` (≈ 3.5 dk).
- **Paketler:** `torch 2.14.1+cu130`, `torchvision 0.29.1+cu130`, `numpy 2.4.6`, `Pillow 12.0.0`, `scikit-learn 1.6.1`, `Python 3.13.18` (Final B ile birebir aynı).
- **Veri imzaları (`ctrl_linear_leg41_crop257`, [run.json](run.json)):**
  - `baseline_manifest_sha256`: `b632f62abec0ac4cee8ad4e9b135e6b69dfadba1475c6423a5999fbcaa825bbd`
  - `patched_manifest_sha256` (41 paça): `31d57a9e9bf434587cfddaccccd047d0dcbb9462f3fcc68ec2d5718395901cae`
  - `reviewed_crop_proof_sha256` (257 kırpım): `285e6785779ea18accc645eaa420ffbb20a7e1852f087735b0f59a08ec3ccd4b`
  - `reviewed_crop_proof_digest`: `c626d42fea08031c3b0166d143029a852d055fd6b5c86f011718e8a8240949f2`
  - `derived_input_manifest_sha256`: `fbbc061349f12b2509238b4b047299becc7a934333ec9613c235e18e41e68a76`
  - `derived_dataset_sha256`: `ce99c206731c9326494beb750439bc01b90dac5ae12f68c5e2f0e14729d86b2f`
- **Büyük ağırlıklar Git'e eklenmedi; Google Drive paketleri:**
  - [Drive klasörü (`CS423_leg_shape_improvement`)](https://drive.google.com/drive/folders/1QzgCPFvW54sThJYfPveINOVfHQULJhPq)
  - [En iyi model tam paketi (`ctrl_linear_leg41_crop257_full_handoff.zip`)](https://drive.google.com/file/d/1LBYyVJRfo_5AhmWKHb2occ56JxveOwu5/view) — `88,418,116` bayt, SHA-256: `1a8766bfe8ad31fed40af4c268cff6186f244383ed492b61f6c7b89966a839bf`
  - `ctrl_linear_leg41_crop257/best.pt` — `95,105,505` bayt, SHA-256: `028cff00c1bc6f5bf4044ebb33532d2f552f349a25067125251ebc45498749b6`
  - [Küçük sonuçlar ZIP (`leg_shape_improvement_small_results.zip`)](https://drive.google.com/file/d/1ejdYaS18UV0a5Mh162Z7B-n-uxqaOBcx/view) — `292,449` bayt, SHA-256: `ba86d93ac01bf265ecb530a5ab5ab85654c0709ccb490d6d4872c5bd810da0e5`
  - Dosya envanteri: [handoff_inventory.csv](handoff_inventory.csv)
- Renk görevi dosyalarına, demo varsayılanına, `deliverables/` sunum/rapor dosyalarına ve ana veri etiketlerine dokunulmadı.
