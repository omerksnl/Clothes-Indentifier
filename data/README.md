# Ortak etiketleme verileri

| Kişi | Seçilmiş | Etiketli | Dışlanmış | Etiketlenecek |
| --- | ---: | ---: | ---: | ---: |
| Ömer | 1.800 | 1.794 | 6 | 0 |
| Bora | 1.800 | 1.800 | 0 | 0 |
| Emir | 1.800 | 1.798 | 2 | 0 |
| Toplam | 5.400 | 5.392 | 8 | 0 |

20261207 turunda herkese mevcut stoktan yeni 600 ürün ayrıldı: tshirt, shirt,
trousers, sweater ve sweatshirt türlerinden 120'şer; kadın/erkek 300/300.
Kullanılmamış eşofman altı kalmadığından bu turdaki dağılım kullanıcı onayıyla değişti.
Kişisel toplam kaynak seçimlerinde beş türden 320'şer, sweatpants türünden 200 ürün var.
Bunlar kaynak sınıflarıdır; görsel etiketler kotayı korumak için değiştirilmez.
Ürün ve görüntü SHA-256 çakışması yoktur. Emir'in önceki turdan gelen kümülatif
kadın/erkek dağılımı 908/892; diğer kişilerin 900/900'dür.

Güncel ortak çalışma `data/etiketli/` kökündedir:

- `labels.csv`: etiketler; ilk beş sütun `photo_id,feature,label,coords,status`.
  `source,product_id,labeler,annotator,model,reviewer` alanları kökeni korur.
- `selection.csv`: seçilmiş ürünler, fotoğraf yolları ve SHA-256 değerleri.
- `dataset_index.csv`, `excluded_photos.csv`: etiketli/dışlanmış/bekleyen hesabı.
- `review_queue.csv`, `scrape_corrections.csv`: belirsizlikler ve otomatik uygulanmayan kaynak önerileri.
- `manifest.json`: güncel sayılar ve LF-normalize metin hash'leri.
- `review_status.json`: önceki 3.595 fotoğrafın ekip AI incelemesini bağlayan kayıt;
  fotoğraf bazlı parmak izleri yeni ekler yüzünden eski incelemeyi kaybettirmez.

`etiketli/omer/`, `bora/`, `emir/` kişilerin 1.800'er seçim/görev görünümünü tutar.
Ortak kök günceldir; değişiklik sonrası kişisel CSV, Label Studio görünümü ve manifest eşitlenir.
İlk 1.200 eski teslimdir; 1200:1800 aralığı yeni turdur (Python dilimleme).
`ai_labels.csv` ve `new600_ai_labels.csv` geçmiş ilk çıktılardır; değiştirilmez.
Ömer'in bu turdaki ilk çıktısı `omer/ai_labels_20261207.csv`, Bora'nın ilk çıktısı
`bora/ai_labels_20261207.csv` içindedir. Ömer'in yeni 597 fotoğrafı Bora tarafından
incelendi. Emir'in yeni 600'ü Ömer tarafından 8 Aralık'ta incelendi; toplam 4.792
geçerli AI inceleme parmak izi var. Bora'nın yeni 600 AI etiketi
Emir'in incelemesini bekler; etiketli olmak insan doğrulaması değildir.

İlk etiketleme paketleri tamamlandı; `etiketlenecek/` altında bekleyen görev yoktur.
Kaynak görevleri kişisel `tasks.json` dosyalarında korunur. Mevcut seçimlere tekrar ürün ekleme.

İnceleme kayıtları `inceleme/` altındadır. Güncel geçişler
`inceleme/omer/ozet_20261207.md`, `inceleme/bora/ozet_20261207.md` ve ilgili `round_20261207_summary.json` dosyalarında açıklanır.
`raw/` mağaza kayıtları/fotoğraflardır. `annotations/`, `combined/` ve
`snapshots/pilot_v1/` eski pilotun eğitim/sonuç doğrulama kayıtlarıdır.
Talimat: `docs/annotation_review_prompt.md`.
8 Aralık Ömer incelemesi: `inceleme/omer/gorev_20261208.md` ve fotoğraf bazlı
`kapsam_20261208.csv`. Eksik köken alanlarının Emir tarafından onarımı ayrı görevdir.
