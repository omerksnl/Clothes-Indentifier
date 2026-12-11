# Hata Analizi ve Kontrollü Deney Planı — 11 Aralık 2026

Bu rapor, `113c4d1de` sürümündeki tamamlanmış 8K doğrulama çıktıları, güncel eğitim/kırpma kodu ve `data/etiketli/` kapsamı üzerine kuruludur. Tüm kararlar yalnız **validation** (300 fotoğraf) verisine ve kod incelemesine dayanır; test kümesi ayar seçimi için kullanılmaz.

## 1. Envanter — İncelenen ve Eksik Küçük Dosyalar

**Repoda incelenen dosyalar (`113c4d1de`):**
- Sonuçlar: `docs/pipeline_v2_local_results.md`, `reports/pipeline_v2_local_20261211/summary.csv`, `reports/pipeline_v2_local_20261211/features.csv`, `reports/experiments_3k_20261207/README.md`
- Protokol & sorun kayıtları: `docs/training.md`, `docs/training_issues.md`, `docs/pipeline.md`, `docs/pipeline_v2.md`
- Kod: `src/training/experiment_data.py`, `experiment_models.py`, `experiment_metrics.py`, `experiment_analysis.py`, `pipeline.py`, `pipeline_v2.py`
- Veri: `data/etiketli/` (8.975 aktif ürün; `d700aea20` kaynak veri sürümünden sonra 8 hariç tutma ve 37 görsel düzeltme içerir; `pipeline_v2_local` `d700aea20` ile 8.383 train / 300 val / 300 test üzerinde koşmuştur)

**Fotoğraf bazlı confusion matrix, kırpım yarar/zarar galerisi ve öğrenme eğrisi için gereken küçük dosyalar (model ağırlığı `.pt` gerekmez):**
1. `experiments_8k_v1/splits.json` (tam 300 validation `photo_id` listesi)
2. `.cache/local_pipeline_v2/`: `boxes.json`, `finetune_seed423_verified_crop_v2/{run.json, history.json, validation_predictions.json, baseline_validation_predictions.json}`
3. `experiments_pipeline_8k_v1/finetune_seed423_crop_v1_resume_t4/`: `run.json`, `history.json`, `validation_predictions.json` (isteğe bağlı: `experiments_pipeline_8k_v1/boxes.json`)
4. `experiments_8k_v1/finetune_trainall_seed423_8k_reviewed_v1/`: `run.json`, `history.json`

Bu dosyalar sağlandığında hazır CLI aracı tüm fotoğraf bazlı tabloları ve açıklamalı görsel hata galerisini tek komutta üretir:
```bash
python -m src.training.error_report \
  --splits /path/to/splits.json \
  --predictions full_image_8k=/path/to/baseline_validation_predictions.json \
                pipeline_v1=/path/to/v1_validation_predictions.json \
                pipeline_v2=/path/to/v2_validation_predictions.json \
  --baseline-name full_image_8k --crop-name pipeline_v2 \
  --boxes /path/to/v2/boxes.json \
  --histories full_image_8k=/path/to/8k_history.json \
              pipeline_v1=/path/to/v1_history.json \
              pipeline_v2=/path/to/v2_history.json \
  --output reports/error_analysis_20261211/per_photo
```

---

## 2. Validation Metrik Özeti ve Çoğunluk Referansı

Aynı 300 validation fotoğrafı (`team_ai_reviewed`), fallback örnekleri dahil:

| Yöntem | Macro-F1 | Tür Acc | Tüm Bilinen Ayrık Tam Eşleşme | RGB MAE ↓ (0–255) | Renk Presence Micro-F1 |
|---|---:|---:|---:|---:|---:|
| Tam görüntü 8K (`encoder_lr=1e-5`) | 0.6451 | %78.00 | %25.33 | 33.62 | 0.7852 |
| Pipeline v1 (L4→T4 devam, `pad=0.08`) | **0.6617** | %78.33 | **%32.33** | **31.37** | **0.8026** |
| Pipeline v2 yerel (RTX 4050, `pad=0.15`) | 0.6611 | **%79.33** | %30.67 | 33.00 | 0.8022 |
| *Referans:* Tam görüntü 8K (`encoder_lr=3e-5`, `docs/training.md`) | **0.6769** | — | — | — | — |

**Özellik bazlı validation macro-F1 ve veri seti çoğunluk referansı** (ayrıntı: [feature_comparison.csv](feature_comparison.csv)):

| Özellik | Val n | Val Desteksiz Sınıf | Veri Çoğunluk Sınıfı (Oran / Macro-F1) | Full 8K F1 | v1 F1 | v2 F1 | v2 − Full | v2 Acc / Micro-F1 | Acc − F1 Farkı |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| `fabric_appearance` | 299 | `leather_like`, `terry` | `smooth` (%72.7 / 0.077) | 0.3106 | **0.4617** | 0.3159 | +0.0053 | 0.8395 | **+0.5236** |
| `decoration` (multi) | 300 | — | `none` (%80.9 / 0.149) | 0.4328 | **0.4492** | 0.4387 | +0.0058 | 0.8951 | **+0.4564** |
| `trouser_length` | 80 | — | `full_length` (%87.7 / 0.467) | **0.6880** | 0.6388 | 0.5266 | **−0.1613** | 0.7750 | +0.2484 |
| `leg_shape` | 80 | `other` | `straight` (%34.9 / 0.086) | **0.5554** | 0.5225 | 0.5350 | **−0.0204** | 0.6000 | +0.0650 |
| `neckline_shape` | 194 | `scoop_u`, `square` | `round_crew` (%44.9 / 0.089) | **0.5924** | 0.5611 | 0.5814 | −0.0111 | 0.6804 | +0.0991 |
| `collar_shape` | 197 | `shawl_collar` | `collarless` (%52.8 / 0.077) | 0.5377 | 0.5876 | **0.6504** | **+0.1127** | 0.8376 | +0.1872 |
| `pattern` | 300 | `polka_dot` | `solid` (%76.0 / 0.144) | **0.7170** | 0.7163 | 0.7132 | −0.0038 | 0.8367 | +0.1234 |
| `sleeve_length` | 172 | `three_quarter` | `long` (%63.8 / 0.156) | 0.6714 | 0.6711 | **0.7328** | **+0.0614** | 0.9360 | +0.2032 |
| `garment_type` | 300 | — | `trousers` (%18.9 / 0.053) | 0.7803 | 0.7826 | **0.7938** | +0.0135 | 0.7933 | −0.0004 |
| `waist_closure` (multi) | 78 | — | `button_zip` (%46.6 / 0.000) | 0.8005 | 0.8136 | **0.8143** | +0.0138 | 0.8228 | +0.0085 |
| `pleats` | 80 | — | `absent` (%92.6 / 0.481) | 0.6984 | 0.7587 | **0.8547** | **+0.1563** | 0.9250 | +0.0703 |
| `hood` | 66 | — | `absent` (%83.5 / 0.455) | 0.9568 | **0.9767** | **0.9767** | +0.0199 | 0.9848 | +0.0081 |

**Kritik okuma:**
- Yüksek accuracy öğrenme kanıtı değildir: `fabric_appearance` (%83.95 acc → 0.3159 F1) ve `decoration` (0.8951 micro-F1 → 0.4387 macro-F1) neredeyse yalnız çoğunluk sınıflarını (`smooth`, `none`) yakalıyor.
- `trouser_length` v2'de %77.50 accuracy ve 0.5266 F1 ile veri seti çoğunluk sabit tahmininin (%87.7 / 0.467 F1) çok az üzerinde kalmış ve tam görüntüye göre **−0.1613 F1** kaybetmiştir.
- Renk hatası ayrık özelliklerden ayrı incelendiğinde: v1 RGB MAE'yi 33.62 → **31.37** düşürmüş, v2 ise 33.00'e geri dönmüştür (daha geniş %15 kenar payı daha fazla arka plan/ten/diğer kıyafet pikseli alır + donanım/micro-batch farkı).

---

## 3. Açıklamalı Hata Galerisi ve Confusion Matrix Durumu

Repoda fotoğraf bazlı tahmin JSON'ları ve `boxes.json` bulunmadığı için 300 validation fotoğrafının confusion matrix'i (`sweater`/`sweatshirt`, `trousers`/`sweatpants`, yaka/kol/paça karışıklıkları) ve görsel hata galerisi bu commit'te üretilememiştir.

Bunun yerine `src/training/error_report.py` eklendi ve birim testiyle doğrulandı (`tests/test_error_report.py`, 23/23 test geçti). Bölüm 1'deki küçük JSON dosyaları sağlandığında, her hata örneğini orijinal fotoğraf + `raw_box` (mavi) + `box` (kırmızı) + kırpım + truth/tahminlerle `gallery.html` ve `paired_crop_photos.csv` (kırpım yarar/zarar ve fallback ayrımı) olarak üretecektir.

---

## 4. Önceliklendirilmiş En Önemli Üç Sorun

### Sorun 1 (Baskın): Özellik öğrenimi / optimizasyon darboğazı (`encoder_lr=1e-5` ve micro-batch maskeli loss ölçeklemesi)
- **Kanıt:**
  - `docs/training.md` (s. 53–55): Tam görüntü 8K modelinde yalnız `encoder_lr` `1e-5 → 3e-5` yapıldığında validation macro-F1 **0.6440 → 0.6769 (+0.0328)** arttı. Bu tek hiperparametre artışı, tüm kırpma pipeline'ının getirdiği +0.0165 F1 artışının **iki katıdır**. Hem v1 hem v2 hâlâ `encoder_lr=1e-5` ile eğitildi.
  - Kod bulgusu (`src/training/experiment_models.py:130-156, 286`): `loss_for` her özelliğin loss'unu yalnız o micro-batch içindeki `known` örneklerin ortalaması olarak hesaplıyor, ardından `loss * len(indices) / window_size` ile ölçekliyor. RTX 4050'de `micro_batch=4` iken kapsamı %22–26 olan alt giyim/kapüşon başlıkları (`leg_shape`, `trouser_length`, `pleats`, `waist_closure`, `hood`) bir micro-batch'te sıkça 0 örnekli kalıyor (~%35 olasılık) veya tek örnek olduğunda 4'lü ortalamaya tam başlık ağırlığıyla giriyor. Bu durum `micro_batch=4` ile `16/32` arasında gradyan dağılımını değiştiriyor.
- **Yorum:** Mevcut performans tavanının ana sebebi kırpma yokluğu değil, encoder adaptasyon hızı ve küçük micro-batch'te seyrek başlıkların gradyan ölçeklemesidir.

### Sorun 2: Kırpmanın üst giyim detaylarına yardım ederken alt giyim bağlamını ve renk/kumaşı bozması
- **Kanıt (`features.csv`):**
  - Üst giyim detayları v2'de belirgin yükseldi: `collar_shape` **0.5377 → 0.6504 (+0.1127)**, `sleeve_length` **0.6714 → 0.7328 (+0.0614)**, `pleats` **0.6984 → 0.8547 (+0.1563)**, `garment_type` **0.7803 → 0.7938 (+0.0135)**.
  - Buna karşılık alt giyim uzunluk/paça geriledi: `trouser_length` **0.6880 → 0.6388 (v1) → 0.5266 (v2, −0.1613)**; `leg_shape` **0.5554 → 0.5225 (v1) → 0.5350 (v2, −0.0204)**.
  - Renk MAE v1→v2'de **31.37 → 33.00** (+1.64) kötüleşti; `fabric_appearance` v1→v2'de **0.4617 → 0.3159** (−0.1458) düştü.
- **Mekanizma:** `trouser_length` (`full_length` vs `cropped`) özellikle kişi üzeri fotoğraflarda (%72.5 `model`) ayak bileği/ayakkabı/zemin bağlamına dayanır. Kırpma pantolonu izole edince bu bağlam kayboluyor. Ayrıca v2'de 300 validation fotoğrafının 47'si (%15.7) zaten tam görüntüye dönmüştür (29'u kutu görüntüyü kaplıyor, 16'sı üst/alt belirsizliği).

### Sorun 3: Şiddetli sınıf dengesizliği ve `decode()` sabit 0.5 eşiği (`fabric_appearance`, `decoration`)
- **Kanıt (`data_coverage.csv`, `features.csv`, `experiment_models.py:126,143,163`):**
  - `fabric_appearance`: `smooth` %72.7 (6.470/8.894); `corduroy` 31, `velvet_like` 32, `shiny_satin_like` 40, `fleece_fuzzy` 46, `leather_like` 7, `terry` 2. Validation'da `leather_like` ve `terry` sıfır destekli; model macro-F1 0.3159'da takılıyor.
  - `decoration` (multilabel): `none` %80.9 (7.244/8.949); `geometric` 166, `floral` 177, `logo` 222. Eğitimde `pos_weight = clip(sqrt((N-pos+1)/(pos+1)), 0.3, 3.0)` nadir sınıfların logit'lerini yukarı iterken `decode()` sabit `sigmoid >= 0.5` eşiği kullanıyor; bu da nadir etiketlerde precision/recall dengesini bozuyor (micro-F1 0.8951 vs macro-F1 0.4387).

---

## 5. Önceliklendirilmiş Kontrollü Deney Planı

Her deney tek değişkeni değiştirir; tüm kıyaslarda **veri (`d700aea20`), split (`splits.json`), `seed=423`, `epochs=25`, `patience=5`, `head_lr=1e-3`, `weight_decay=1e-4`, donanım/precision/micro-batch** sabit tutulur ve yeni `--tag` kullanılır.

### Deney 1 (İlk sırada): Pipeline v2 kırpımları üzerinde `encoder_lr = 3e-5` (aynı donanım/micro-batch)
- **Bulgu:** Tam görüntüde `encoder_lr=3e-5` tek başına +0.0328 macro-F1 verdi (0.6440 → 0.6769); v2 ise `1e-5` ile 0.6611'de kaldı.
- **Hipotez:** Kırpılmış 384×384 girdiler daha yüksek detay taşıdığı için `encoder_lr=3e-5` ile fine-tune edildiğinde hem tam görüntü `3e-5` (0.6769) hem v2 `1e-5` (0.6611) üzerine çıkacaktır.
- **Tek değişken:** `--encoder-lr 3e-5` (yeni tag: `verified_crop_v2_elr3e5`). Mevcut `boxes.json` cache'i aynen yeniden kullanılır (0 ek dedektör maliyeti).
- **Sabitler:** Aynı `d700aea20` veri/split, aynı dondurulmuş v2 `boxes.json`, `seed=423`, aynı GPU (RTX 4050 `micro_batch=4` BF16 veya tek Colab L4 `micro_batch=16` BF16 — hangisi seçilirse v2 `1e-5` referansı da aynı GPU'da karşılaştırılır).
- **Başarı ölçütü (validation):** Toplam `selection_macro_f1 ≥ 0.685` (tam görüntü `3e-5`'in +0.008 üzeri) **ve** `fabric_appearance` ≥ 0.42 **ve** `color_mae_rgb ≤ 31.5`.
- **Maliyet:** Kutu hazırlığı 0 dk (cache'ten); eğitim ~54 dk (RTX 4050) veya ~25–30 dk (Colab L4).

### Deney 2: Alt giyim (`trousers`/`sweatpants`) için tam görüntü bağlamını koruyan hibrit yönlendirme (veya ikili giriş)
- **Bulgu:** V2 kırpımı üst giyimde (`collar_shape` +0.113, `sleeve_length` +0.061) belirgin fayda sağlarken alt giyimde `trouser_length` −0.161 ve `leg_shape` −0.020 kaybetti.
- **Hipotez:** Alt giyimde kırpma ayak bileği/vücut oranını kestiği için, yalnız `upper` ailesini kırpıp `lower` ailesinde tam görüntüyü korumak (veya alt kenarda yere kadar genişletmek) `trouser_length` ve `leg_shape` kaybını geri alırken üst giyim kazanımlarını korur.
- **Tek değişken:** Yönlendirme kuralı (`lower` ailesi için tam görüntü / alt kenar uzatma; yeni `--output` ve yeni `--tag`).
- **Sabitler:** Aynı `d700aea20`, `splits.json`, `seed=423`, Deney 1'de seçilen `encoder_lr`, aynı GPU/precision/micro-batch.
- **Başarı ölçütü (validation):** `trouser_length` ≥ 0.68 ve `leg_shape` ≥ 0.56'ya dönerken `collar_shape` ≥ 0.64, `sleeve_length` ≥ 0.72 korunur ve toplam macro-F1 ≥ +0.015 artar.
- **Maliyet:** `boxes.json` mevcut coarse tahminlerini korur; yalnız `lower` kutu seçimi güncellenir (<1 dk) + ~25–54 dk eğitim.

### Deney 3: Multilabel (`decoration`, `waist_closure`) validation eşik kalibrasyonu (sıfır yeniden eğitim!) + maskeli micro-batch loss düzeltmesi
- **Bulgu:** `decoration` micro-F1 0.8951 iken macro-F1 0.4387; `pos_weight` (≤3.0) ile eğitilen logit'ler sabit 0.5 eşiğiyle çözülüyor.
- **Hipotez:** (a) Yeniden eğitim olmadan mevcut en iyi checkpoint üzerinde her multilabel sınıf için validation'da (veya out-of-fold) eşik ayarı `decoration` macro-F1'ini yükseltir. (b) Ayrı bir dalda `loss_for` içinde seyrek özelliklerin etkili batch boyutuna göre normalize edilmesi `micro_batch=4` (RTX 4050) ile `16` (L4) arasındaki tutarsızlığı ve `fabric_appearance` varyansını azaltır.
- **Tek değişken:** Önce (a) yalnız post-processing eşik seçimi (eğitim yok, CPU <1 dk); sonra (b) ayrı dalda yalnız `loss_for` normalizasyonu.
- **Başarı ölçütü:** (a) `decoration` macro-F1 ≥ +0.04 artarken `micro_f1` > 0.87 kalması; (b) aynı seed'de `micro_batch=4` ve `micro_batch=16` validation macro-F1 farkının ≤ 0.005'e inmesi.
- **Maliyet:** (a) <1 dk CPU; (b) 1 tam fine-tune koşusu (~25–54 dk).

---

## 6. Hedefli Veri Kapsama Eksikleri (Toplu Scrape / Yeniden Etiketleme Yok)

Mevcut 8.975 aktif üründe ([data_coverage.csv](data_coverage.csv)) en somut kapsama açıkları:
1. **`sweatpants` hacim ve kaynak açığı:** Toplam **896** ürün (diğer 5 tür 1.477–1.698 bandında; neredeyse yarı yarıya eksik). `mango` = **0**, `flat_lay` = **99**, `product_only` = **86** (%79.4 `model`).
2. **`trousers` kaynak yoğunlaşması:** %99.9'u yalnız `lcw` (998) ve `mango` (698); `koton` = **2**, `defacto` = **0**, `loft` = **0**.
3. **Validation'da sıfır destekli veya aşırı nadir sınıflar:**
   - `fabric_appearance`: `terry` (2), `leather_like` (7), `corduroy` (31), `velvet_like` (32), `shiny_satin_like` (40), `fleece_fuzzy` (46).
   - `neckline_shape`: `square` (7), `scoop_u` (17).
   - `collar_shape`: `shawl_collar` (7), `turtleneck` (51).
   - `pattern`: `polka_dot` (30).
   - `sleeve_length`: `elbow` (54), `three_quarter` (75).
   - `leg_shape`: `other` (0), `barrel` (57).
4. **Önerilen küçük sınama:** Önce eğitim ayarları (Deney 1–2) sabitlendikten sonra, yalnız `sweatpants` (`flat_lay`/`product_only` ağırlıklı ~150–200 ürün) ve `fabric_appearance` nadir sınıfları (`fleece_fuzzy`, `corduroy`, `velvet_like`) için mevcut 17K ham havuzdan hedefli ~200–300 örnek eklenip sabit validation üzerinde fark ölçülmelidir. Şüpheli etiketler görsel hata galerisi üretildiğinde ayrı bulgu listesine işlenecektir.

---

## 7. Açık Yöntem Sorunları ve Çıkarım Sınırları

1. **`frozen_features` soğuk/sıcak cache RNG tüketimi (`docs/training_issues.md`, `src/training/experiment_models.py:217-236`):** Kodda doğrulandı. `random.seed`/`np.random.seed`/`torch.manual_seed` (satır 217–221) çağrıldıktan **sonra** `frozen_features(...)` (satır 234) çalışıyor; soğuk cache durumunda `resnet50` + `DataLoader` Torch/Python RNG durumunu tüketiyor ve `AttributeModel` head ağırlıkları (satır 236) farklı başlangıç değerleriyle kuruluyor. Bu nedenle 8K frozen LR / weight decay kıyasları saf hiperparametre etkisi olarak yorumlanmamalıdır. Düzeltme (head kurulumu öncesi seed reset veya `frozen_features`'ın izole RNG ile çalışması) aktif eğitim kodunu etkileyeceği için ayrı bir dalda ve yeni tag'le uygulanmalıdır.
2. **Donanım, micro-batch ve PyTorch sürümü karışması:** V1 Colab L4→T4 devam koşusu (`Torch 2.14.1+cu130`), v2 yerel RTX 4050 (`micro_batch=4`, `Torch 2.7.1+cu118`) ile üretildi. Bu nedenle v1 vs v2 farkı (−0.000547 macro-F1) yalnız kırpma kuralına bağlanamaz.
3. **Bağımsız olmayan kırpım doğrulayıcısı:** `pipeline_v2.py` kırpımı mevcut 8K tür modeliyle doğrular; bu model ilk aşamada yüksek güvenle yanıldığında doğrulayıcı da aynı hatayı onaylayabilir.
4. **Tek seed ve incelenmiş test kümesi:** Tüm 8K koşuları tek `seed=423` ile yapıldı; eski 300'lük test daha önce incelendiği için ilerideki test sonuçları "dokunulmamış final test" olarak sunulmamalıdır.
5. **Fotoğraf bazlı neden dağılımı henüz eksik:** `validation_predictions.json` ve `boxes.json` repoda olmadığı için her tekil hatanın "yanlış kıyafet / kırpım / görünmüyor / şüpheli etiket" ayrımı Bölüm 1'deki dosyalar geldiğinde `src.training.error_report` ile tamamlanacaktır.
