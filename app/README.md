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

### Yalnız tam görüntü 8K modeliyle (önerilen ilk adım)
```bash
python -m app.demo --model-dir /yol/experiments_8k_v1/finetune_trainall_seed423_8k_reviewed_v1
```

### Tam görüntü + Kırpma Pipeline v2 birlikte
```bash
python -m app.demo \
  --model-dir /yol/experiments_8k_v1/finetune_trainall_seed423_8k_reviewed_v1 \
  --crop-model-dir /yol/experiments_pipeline_8k_v2/finetune_seed423_verified_crop_v2
```

Ortam değişkenleriyle de çalıştırılabilir (`CLOTHES_MODEL_DIR`, `CLOTHES_PIPELINE_V2_DIR`, `CLOTHES_SOURCE_MODEL_DIR`, `CLOTHES_DEVICE=auto|cpu|cuda`). Uygulama varsayılan olarak yalnız yerelde `http://127.0.0.1:7860` adresinde açılır (`share=False`).

## 4. Gereken Checkpoint ve Metadata Yerleşimi

Model ağırlıkları Git deposuna eklenmez. Her model klasöründe en az şu iki dosya bulunmalıdır:

```text
<model_klasoru>/
├── run.json    # method (finetune|frozen), image_size=384, classes, multilabel (+ v2 için pipeline bloğu)
└── best.pt     # {'model': state_dict, 'epoch': ...}
```

- **Tam görüntü yuvası (`--model-dir`):** `run.json` içinde `pipeline` anahtarı olmamalıdır (`finetune` veya `frozen` desteklenir).
- **Kırpma Pipeline v2 yuvası (`--crop-model-dir`):** `run.json` içinde `pipeline.version == 2` olmalı ve `pipeline.checkpoint_sha256` değeri `--source-model-dir` (veya `--model-dir`) altındaki `best.pt` SHA-256'sıyla eşleşmelidir. Tam görüntü ve kırpım ağırlıkları karıştırılırsa adaptör işlemi reddeder.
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
- **Bekleyen (henüz tamamlanmayan):**
  - Gerçek eğitilmiş 8K tam görüntü (`experiments_8k_v1/finetune_trainall_seed423_8k_reviewed_v1/{run.json, best.pt}`) ve v2 kırpım (`.cache/local_pipeline_v2/finetune_seed423_verified_crop_v2/{run.json, best.pt}`) ağırlıkları bu yerel makinede bulunmadığından **gerçek eğitilmiş ağırlıkla uçtan uca demo doğrulaması henüz yapılmamıştır**. Bu dosyalar sağlandığında yukarıdaki 5 kategorilik nitel kontrol tamamlanacaktır.
