# Güncel 600'lük etiket seti

Bu klasör `balanced600_v1` turunun düzeltilmiş güncel çıktısıdır. Yeni çalışma
ve incelemelerde eski `submissions/openai/balanced600_v1/labels.csv` yerine
buradaki `labels.csv` / `ai_labels.csv` kullanılmalı. Eski teslim ham kayıt olarak
korunur. Zara pilotunun aktif eğitim tabloları bu işlemle değiştirilmedi.

- `dataset_index.csv`: ilk seçilen 600 fotoğrafın tamamı; 599 needs_review,
  tek hedefi belirsiz katlı ürün yığını olan 1 fotoğraf excluded.
- `labels.csv` ve `ai_labels.csv`: 599 fotoğrafın güncel etiketleri. Önceden yerel
  doğrulamada düşen 151 yanıtın tamamı alan bazında düzeltilerek geri alındı.
- `model_predictions_corrected.json`: düzeltilmiş yapılandırılmış tahminler.
- `label_studio_predictions.json`: 600 görev; 599'unda düzeltilmiş AI tahmini var,
  dışlanan görevde tahmin yok. İnsan annotation'ı olarak içe aktarılmaz.
- `review_changes.csv`: gerçek etiket, renk noktası ve bölge farkları; eski/yeni
  değerler koordinatlarıyla birlikte saklanır.
- `review_queue.csv`: eksik çizimler ve çözümlenmemiş sınıf/özellik kararları.
- `visual_corrections.json`: fotoğrafa bakılarak verilen düzeltme kararları.
- `scrape_corrections.csv`: kaynakla fark önerileri; ham mağaza kayıtlarına
  otomatik uygulanmadı. Bu dosyadaki farklar insan onaylı kaynak düzeltmesi değildir.

600 fotoğraf desen ve renk noktaları bakımından tarandı. Bildirilen yanlış
kutular yeniden çizildi; bütün diğer kutuların eksiksiz görsel doğruluğu
onaylanmadı. Etiketler AI kökenli ve needs_review olarak kalır. Görünmeyen
özellikler tahminle doldurulmaz; yakın çekimde görünen özellikler korunur.
Başlangıçtaki 100'er adet, kaynak sınıfına göre seçim sayısıdır; düzeltilmiş
görsel sınıfların da 100'er olması zorlanmaz.

Tekrar üretmek için repo kökünde:

```powershell
python data/annotations/reviews/balanced600_v1/review_audit/rebuild.py
```

Bu komut yalnız kayıtlı yanıtları işler, API çağrısı veya eğitim başlatmaz.
Label Studio için dağıtım paketi `output/balanced_600_v1/balanced_600_v1.zip`
güncellendi. Daha önce açılmış insan etiketleme oturumu otomatik değiştirilmedi;
o oturuma yeni tahmin aktarımı mevcut insan çizimlerini koruyarak yapılmalıdır.
