# Ortak etiketleme verileri

| Kişi | Seçilmiş | Etiketli | Dışlanmış | Etiketlenecek |
| --- | ---: | ---: | ---: | ---: |
| Ömer | 1.800 | 1.794 | 6 | 0 |
| Bora | 1.800 | 1.200 | 0 | 600 |
| Emir | 1.800 | 1.198 | 2 | 600 |
| Toplam | 5.400 | 4.192 | 8 | 1.200 |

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
Ömer'in bu turdaki ilk çıktısı `omer/ai_labels_20261207.csv` içindedir.
Yeni 597 AI etiketi Bora'nın incelemesini bekler; etiketli olmak insan doğrulaması değildir.

Arkadaşların bu turdaki 600'er görevi `etiketlenecek/bora/` ve `etiketlenecek/emir/`
altındadır. Kaynak önerileri görsel etiket değildir. ZIP paketleri Git tarafından yok sayılır;
repo üzerinden modelle çalışmak ZIP gerektirmez. Mevcut seçimlere tekrar ürün ekleme.

İnceleme kayıtları `inceleme/` altındadır. Güncel Ömer geçişi
`inceleme/omer/ozet_20261207.md` ve `etiketli/omer/round_20261207_summary.json` içinde açıklanır.
`raw/` mağaza kayıtları/fotoğraflardır. `annotations/`, `combined/` ve
`snapshots/pilot_v1/` eski pilotun eğitim/sonuç doğrulama kayıtlarıdır.
Talimat: `docs/annotation_review_prompt.md`.
