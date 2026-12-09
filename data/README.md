# Ortak etiketleme verileri

| Kişi | Seçilmiş | Etiketli | Dışlanmış | Etiketlenecek |
| --- | ---: | ---: | ---: | ---: |
| Ömer | 2.400 | 2.394 | 6 | 0 |
| Bora | 2.400 | 2.400 | 0 | 0 |
| Emir | 2.400 | 1.798 | 2 | 600 |
| Toplam | 7.200 | 6.592 | 8 | 600 |

20261208 turunda herkese mevcut stoktan farklı yeni 600 ürün ayrıldı:

| Kaynak türü | Ömer | Bora | Emir |
| --- | ---: | ---: | ---: |
| tshirt | 146 | 146 | 146 |
| shirt | 146 | 146 | 146 |
| trousers | 146 | 146 | 147 |
| sweater | 67 | 67 | 66 |
| sweatshirt | 95 | 95 | 95 |
| sweatpants | 0 | 0 | 0 |
| Toplam | 600 | 600 | 600 |

Her yeni seçimde kadın/erkek 300/300. Kalan kazak stoğu yalnız kadın kaynaklıdır.
Eşofman altı yoktu; kalan 200 kazak ve 285 sweatshirt bu turda paylaştırıldı.
Bu turdan sonra aynı filtreyle 173 tshirt, 313 shirt ve 1.690 trousers kalır;
diğer üç türde stok yoktur. Yeni toplama bu 1.800'lük turdan sonra planlanır;
bu teslimde yeni scrape/API yapılmadı.

Bunlar kaynak seçim sınıflarıdır; görsel etiketler sırf kotayı korumak için değiştirilmez.
Ürün ve görüntü SHA-256 çakışması yoktur. Kümülatif kadın/erkek dağılımı
Emir'de 1.208/1.192; diğer kişilerde 1.200/1.200'dür.

Güncel ortak kaynak `data/etiketli/` kökündedir:

- `labels.csv`: etiketler; ilk beş sütun `photo_id,feature,label,coords,status`.
  `source,product_id,labeler,annotator,model,reviewer` ilk kökeni ve incelemeyi korur.
- `selection.csv`: seçilmiş ürünler, fotoğraf yolları ve SHA-256 değerleri.
- `dataset_index.csv`, `excluded_photos.csv`: etiketli/dışlanmış/bekleyen hesabı.
- `review_queue.csv`, `scrape_corrections.csv`: belirsizlikler ve otomatik uygulanmayan kaynak önerileri.
- `manifest.json`: güncel sayılar, tur geçmişi ve LF-normalize metin hash'leri.
- `review_status.json`: önceki 5.392 ve Bora tarafından incelenen Ömer 20261208 (599) dahil toplam 5.991 fotoğrafın geçerli ekip AI incelemesi;
  fotoğraf bazlı parmak izleri yeni seçimler yüzünden eski incelemeyi kaybettirmez.

`etiketli/omer/`, `bora/`, `emir/` kişilerin 2.400'er seçim/görev görünümünü tutar.
Ortak kök günceldir; düzeltmeler sonrası kişisel CSV/Label Studio/manifest eşitlenir.
İlk 1.800 önceki teslimdir; **1800:2400** aralığı yeni turdur (Python dilimleme).
Geçmiş `ai_labels.csv`, `new600_ai_labels.csv`, `ai_labels_20261207.csv` korunur.
Ömer'in bu tur ilk AI çıktısı `omer/ai_labels_20261208.csv` içinde korunur.
Bora'nın bu tur ilk AI çıktısı `bora/ai_labels_20261208.csv` içinde korunur.
Emir'in ilk çıktısı da kendi klasöründe aynı tur adıyla ayrı kaydedilmelidir.

Yeni 600 bekleyen görev `etiketlenecek/emir/` altındadır.
Kişisel `tasks.json` dosyaları da tüm 2.400 görevi tutar. Kaynak tahminleri
`retailer-seed-unreviewed` işaretlidir; ortak labels.csv'ye sahte etiket eklenmedi.
Önceki etiketler ve tamamlanmış 5.392 inceleme kaydı değiştirilmedi.
Ömer'in 600'ü Bora tarafından incelendi (599 çapraz incelenmiş + 1 yanlış dışlama `lcw_w5l478z8_53a37ded3e` geri alınarak Bora tarafından etiketlendi); Bora'nın 600'ü 600 etiketli/0 dışlama ile tamamlanıp Emir'in incelemesini bekler. Emir'in 600 görevi henüz kaynak önerisidir.
Görsel raporlar: `inceleme/omer/ozet_etiketleme_20261208.md` ve `inceleme/bora/ozet_tur20261208.md`.
ZIP paketleri Git'e eklenmez; repo üzerinden modelle çalışmak ZIP gerektirmez.

İnceleme geçmişi `inceleme/` altındadır. `raw/` mağaza kayıtları/fotoğraflardır.
`annotations/`, `combined/`, `snapshots/pilot_v1/` eski pilotun eğitim doğrulama kayıtlarıdır.
Rehber: `docs/data_labeling.md` ve `docs/etiketleme_rehberi.png`.
Eski ekip promptları önceki tura aittir; bu turun kapsamı 1800:2400'dür.
