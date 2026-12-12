# CS423 / CS466 — Kıyafet Özellik Tanıma Demo Uygulaması

Tek ekranlı, Türkçe Gradio demo uygulaması (`app/demo.py`) ve arayüzden ayrılmış yeniden kullanılabilir çıkarım adaptörü (`app/inference.py`).

## 1. Kurulum

```bash
pip install -r requirements-app.txt
# İsteğe bağlı: Kırpma Pipeline v2 modu için
pip install -r requirements-pipeline.txt
```

## 2. Colab'da Çalıştırma (Önerilen)

1. Notebook'u Colab'da açın: `https://colab.research.google.com/github/omerksnl/Clothes-Indentifier/blob/main/notebooks/Demo_Colab.ipynb`
2. Private repo için Colab **Secrets** (sol menüde anahtar simgesi) içine `GITHUB_TOKEN` (en az `Contents: Read-only`) ekleyin; ekli değilse Hücre 2 gizli giriş ister.
3. **Hücre 1** içinde Drive'daki model klasörünü ayarlayın:
   - `MODEL_DIR = '/content/drive/MyDrive/CS423/experiments_8k_v1/finetune_trainall_seed423_8k_reviewed_v1'`
   - İsteğe bağlı v2 kırpım modeli varsa `CROP_MODEL_DIR` yolunu girin; yoksa `None` bırakın (temel tam görüntü demosu tek başına çalışır).
4. Hücreleri sırayla çalıştırın (**Hücre 1 → 2 → 3 → 4**). GPU varsa CUDA, yoksa CPU otomatik kullanılır.
5. **Model değiştirme / yeniden başlatma:** Yeni eğitim tamamlandığında yalnız **Hücre 1**'de `MODEL_DIR` (ve varsa `CROP_MODEL_DIR`) yolunu güncelleyip **Hücre 3** ve **Hücre 4**'ü yeniden çalıştırın. Hücre 4 önceki açık Gradio sunucusunu kapatıp yenisini başlatır. Colab oturumu kapanırsa **Hücre 1 → 2 → 3 → 4** tekrar çalıştırılır.
6. **Geçici bağlantı ve gizlilik:** Colab'da açılan Gradio bağlantısı yalnız oturum açıkken çalışan geçici paylaşılabilir demo bağlantısıdır. Drive klasörüne dosya yazılmaz, yüklenen fotoğraflar Drive'a kaydedilmez ve token/özel yollar arayüzde gösterilmez.

## 3. Yerelde Tek Komutla Çalıştırma

### Kazanan V3 B modeliyle (V2 yönlendirme + kırpım — önerilen)
```bash
pip install -r requirements-app.txt
pip install -r requirements-pipeline.txt
python -m app.demo \
  --source-model-dir /yol/experiments_8k_v1/finetune_trainall_seed423_8k_reviewed_v1 \
  --crop-model-dir /yol/Clothes_Identifier_V3_BCD/finetune_seed423_v3_B_crop_lr3e5_colab
```
> B modeli V2 kırpımlarıyla eğitildiği için doğrudan `--model-dir` (tam görüntü) yuvasına verilmez; adaptör bunu bilinçli olarak reddeder. Hem B kırpım hem tam görüntü kıyas modunu birlikte açmak için `--model-dir` olarak kaynak 8K klasörünü ekleyebilirsiniz. Multilabel eşikleri varsayılan `0.5` olarak korunur (`crossfit` toplam F1'i iyileştirmedi).

### Yalnız tam görüntü 8K modeliyle
```bash
python -m app.demo --model-dir /yol/experiments_8k_v1/finetune_trainall_seed423_8k_reviewed_v1
```

Ortam değişkenleriyle de çalıştırılabilir (`CLOTHES_MODEL_DIR`, `CLOTHES_PIPELINE_V2_DIR`, `CLOTHES_SOURCE_MODEL_DIR`, `CLOTHES_DEVICE=auto|cpu|cuda`). Uygulama varsayılan olarak yalnız yerelde `http://127.0.0.1:7860` adresinde açılır (`share=False`).

Hazır gerçek fotoğraflar için komuta `--examples foto1.jpg foto2.jpg`
eklenebilir. Bir örneği seçip **Analiz et** düğmesine basın; sonuç gerçek modelden
üretilir. Yeni fotoğraf seçildiğinde önceki sonuçlar temizlenir. Gerçek B çıktıları,
300 fotoğraflık doğrulama tekrarı ve hata galerisi:
[B validation/demo incelemesi](../reports/B_validation_demo_20261212/README.md).

- **GPU ve CPU davranışı:** Hem tam görüntü modu hem Kırpma Pipeline (V2 yönlendirme + Grounding DINO + B modeli) GPU (`cuda`) ve CPU (`cpu`) üzerinde çalışır; `DEVICE=auto` GPU varsa CUDA seçer. CPU'da tam görüntü çıkarımı hızlıdır, ancak Grounding DINO dedektör sorguları nedeniyle kırpma modu GPU'ya kıyasla belirgin biçimde yavaş çalışır.

### Hedef kıyafet seçimi

**Hedefi değiştir** bölümünde otomatik yönlendirme, tür seçimi ve elle kutu seçimi bulunur.
Tür seçimi dedektör sorgusunu yönlendirir; B modelinin son tür tahminini zorlamaz.
**Elle seç** modunda yüklenen fotoğrafta kıyafetin iki karşı köşesine tıklayın, sonra **Analiz et** düğmesine basın.
Seçilen alan sonuç tarafında görünür; ikinci bir yükleme/önizleme alanı yoktur.
Üçüncü tıklama yeni kutu başlatır; fotoğraf veya seçim modu değişince kutu sıfırlanır.
Elle kutuya ek pay uygulanmaz. Tür araması doğrulanmış kutu bulamazsa tam görüntüye döner;
bu durumda elle kutu seçebilirsiniz.

Kullanıcı destekli sonuçlar otomatik doğrulama skorundan ayrıdır.
[15 örneklik karşılaştırma ve renk noktası incelemesi](../reports/target_selection_20261212/README.md).

Ana görünümde fotoğraf, analiz ve ilgili özellikler gösterilir. Model bilgileri **Teknik ayrıntılar**,
seçilen kutu **Kırpma ayrıntıları** altında bulunur. Renklerin RGB değerleri renk örneklerinin araç ipucundadır.
Sadeleştirme, [NN/g'nin aşamalı gösterim ilkesi](https://www.nngroup.com/articles/progressive-disclosure/)
ve [Cloudinary'nin yükleme/analiz akışı](https://cloudinary.com/documentation/analyze_assets) temel alınarak yapıldı.
Bu arayüz turunda kullanıcının isteğiyle test veya tarayıcı kontrolü yapılmadı.

## 4. Gereken Checkpoint ve Metadata Yerleşimi

Model ağırlıkları Git deposuna eklenmez. Her model klasöründe en az şu iki dosya bulunmalıdır:

```text
<model_klasoru>/
├── run.json    # method (finetune|frozen), image_size=384, classes, multilabel (+ v2 için pipeline bloğu)
└── best.pt     # {'model': state_dict, 'epoch': ...}
```

- **Tam görüntü yuvası (`--model-dir`):** `run.json` içinde `pipeline` anahtarı olmamalıdır (`finetune` veya `frozen` desteklenir).
- **Kırpma Pipeline yuvası (`--crop-model-dir`):** `run.json` içinde `pipeline.version == 2` **veya** `pipeline.version == 3` + `pipeline.v3_policy == 'v2'` (kazanan V3 B modeli) olmalı ve `pipeline.checkpoint_sha256` değeri `--source-model-dir` altındaki kaynak 8K `best.pt` SHA-256'sıyla eşleşmelidir. `upper_only` (C), `full_image` (D) veya tam görüntü modelleri bu yuvada reddedilir; B modeli de tam görüntü yuvasında reddedilir.
- Eski Zara pilotu (`models/efficientnetv2s_pilot_v1/`) farklı mimari (`EfficientNetV2-S`) ve eski şema kullandığından bu adaptör tarafından bilinçli olarak reddedilir.

## 5. Yeni Model Geldiğinde Güncelleme Talimatı

1. Yeni eğitim çıktısından `run.json` ve `best.pt` dosyalarını yeni bir klasöre (ör. `models/finetune_8k_elr3e5/`) kopyalayın.
2. Uygulamayı yeni `--model-dir` (veya `CLOTHES_MODEL_DIR`) ile başlatın; aynı klasördeki dosya güncellenirse `ModelManager` dosya zaman damgası değişimini algılayıp eski modeli bellekten düşürerek yenisini yükler.
3. Açılışta mimari (`strict=True`), `image_size=384` ve `CATEGORIES`/`MULTILABEL` sıralaması otomatik doğrulanır.
4. Güncelleme sonrası tek bir gerçek fotoğrafla hızlı doğrulama yapın:
   ```bash
   python -c "from app.inference import ModelManager; m=ModelManager('/yol/yeni_model'); print(m.predict('ornek.jpg')['garment_type_tr'])"
   ```

## 6. Nitel Demo Kontrol Listesi (İlk Gerçek Checkpoint Sonrası)

Gerçek 8K checkpoint geldiğinde aşağıdaki 5 sunum kategorisinden örneklerle nitel demo kontrolü yapılmalı (bu liste yeni bir test protokolü veya ayar seçme kümesi değildir):

1. **Tek ürün (`product_only`):** Temiz arka planda tek kıyafet.
2. **Serili (`flat_lay`):** Yüzey üzerine serilmiş üst ve alt giyim.
3. **Kişi üzerinde (`model`):** Üst ve alt kıyafetin birlikte göründüğü tam boy fotoğraf.
4. **Kısmen örtülü:** El/çanta/ceketle yaka, kol veya paçası kısmen kapanan örnek.
5. **Kapsam dışı:** Altı sınıf dışındaki ürün (ör. elbise, ayakkabı, çanta) veya boş/bozuk dosya.

Her gözlem şu üç gruptan biriyle işaretlenip analiz arkadaşına kullanılan model sürümü (`checkpoint_sha256`, `method`, `mode`) ile iletilir:
- **Uygulama/ön işleme/cihaz sorunu** (dosya okuma, EXIF dönmesi, arayüz hatası)
- **Yanlış hedef veya kırpma sorunu** (yanlış kıyafet kutusu, yaka/paça kesilmesi, beklenmedik fallback)
- **Model özellik tahmini hatası** (doğru kıyafet ve görüntüde yanlış tür/özellik/renk)

## 7. Mevcut Kontrol Durumu ve Açık Eksikler

- **Doğrulananlar (`tests/test_app_inference.py`):**
  - Ön işleme `experiment_models.full_image` + `ImageDataset.__getitem__` ile piksel/tensör bazında bire bir eşleşiyor.
  - `finetune` ve `frozen` checkpoint yükleme, CPU çıkarımı (ve varsa CUDA), ikinci istekte model önbellekleme (yeniden yüklememe), dosya/yol değişiminde eski modeli düşürme, eksik/uyumsuz checkpoint (eski pilot `efficientnetv2s_pilot_v1` dahil) ve bozuk dosya reddi test edildi.
  - Yeni fotoğraf yüklendiğinde önceki sonuçların temizlendiği ve Türkçe çıktı alanlarının kapsam dışı alan (`fit`, lif yüzdesi, `presentation`) üretmediği doğrulandı.
- **Gerçek V3 B + 8K yönlendirici canlı doğrulaması (2026-12-12, Colab NVIDIA T4 & CPU):**
  - Kazanan V3 B (`finetune_seed423_v3_B_crop_lr3e5_colab`, `epoch=15`, `checkpoint_sha256=a60fff414b0c`, `pipeline_version=3`, `v3_policy=v2`, eşik `0.5`) ve sabit kaynak 8K yönlendirici (`finetune_trainall_seed423_8k_reviewed_v1`) birlikte uçtan uca doğrulandı (`tests/test_app_inference.py`: **7/7 geçti**).
  - **Tek ürün (`mango_87018653_8cec7e5b2a`):** `Tişört` (`1.000`, `cropped`, `4.77 sn` ilk yükleme dahil).
  - **Kişi üzerinde ardışık iki fotoğraf (`mango_37094111_4d94cfca77` → `mango_37061360_06e58ff35d`):** `Gömlek` (`1.000`, `0.22 sn`) ve `Pantolon` (`0.998`, `0.23 sn`); önbellekteki modeller yeniden yüklenmeden çalıştı.
  - **Kısmen örtülü hedef (`lcw_w6fd60z8_1c0549743b`):** `Tişört` (`0.996`, `cropped`, `0.22 sn`).
  - **Bozuk dosya:** Temiz Türkçe hata mesajı döndü, uygulama çökmedi.
  - **CPU yolu (`device=cpu`, `mode=pipeline_v2`):** Sorunsuz çalıştı (`Tişört`, `21.32 sn`; Grounding DINO nedeniyle GPU’dan belirgin biçimde yavaş).
  - Görsel kayıt: `app/screenshots/v3_B_live_checks_20261212.jpg` ve `app/B_live_verification_20261212.md`.
- **Açık eksikler:**
  - Büyük checkpoint dosyaları (`best.pt`) Git deposuna eklenmez; Google Drive (`/MyDrive/Clothes_Identifier_V3_BCD/` ve `V3_A_handoff.zip`) üzerinden temin edilmelidir.
  - Yerel macOS (Apple Silicon) ortamında CUDA olmadığından `pipeline_v2` modu CPU üzerinde çalışır (~21 sn/fotoğraf); hızlı etkileşimli demo için CUDA GPU (veya `notebooks/Demo_Colab.ipynb`) önerilir.
