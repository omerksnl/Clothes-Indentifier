# Ortak etiketleme verileri

| Kişi | Seçilmiş | Etiketli | Dışlanmış | Etiketlenecek |
| --- | ---: | ---: | ---: | ---: |
| Ömer | 1.200 | 1.197 | 3 | 0 |
| Bora | 1.200 | 600 | 0 | 600 |
| Emir | 1.200 | 600 | 0 | 600 |
| Toplam | 3.600 | 2.397 | 3 | 1.200 |

Her yeni 600'lük ek altı türden 100'er ürün içerir; kümülatif kişisel seçimlerde tür başına 200 ürün vardır.
Bunlar kaynak seçim sınıflarıdır; doğru görsel etiketler sırf kotayı korumak için değiştirilmez.
Eşofman altı stoğu nedeniyle Emir'in yeni 600'ünde kadın/erkek dağılımı 308/292;
diğer iki yeni seçimde 300/300'dür. Ürün ve görüntü SHA-256 çakışması yoktur.

Güncel ortak çalışma `data/etiketli/` kökündedir:

- `labels.csv`: etiketler; ilk beş sütun `photo_id,feature,label,coords,status`.
  `source,product_id,labeler,annotator,model,reviewer` alanları kökeni korur.
- `selection.csv`: bütün seçilmiş ürünler ve fotoğraf yolları/SHA-256 değerleri.
- `dataset_index.csv`, `excluded_photos.csv`: etiketli, dışlanmış ve bekleyen durum hesabı.
- `review_queue.csv`, `scrape_corrections.csv`: inceleme kuyruğu ve otomatik uygulanmayan kaynak önerileri.
- `manifest.json`: güncel sayılar ve LF satır sonuyla hesaplanmış metin dosyası hash'leri.

`etiketli/omer/`, `bora/`, `emir/` içinde herkesin 1.200'er kayıtlık seçim ve görev dosyaları vardır.
Bunlar ortak verinin kişisel görünümleridir; ortak düzeltmeleri eski bir kopyayla ezme.
Düzeltme sonrası ilgili kişinin CSV/Label Studio görünümünü ve manifestini eşitle.
`ai_labels.csv` ilk 600'ün AI teslimidir; Ömer'in ek ilk geçişi `new600_ai_labels.csv` içindedir.
AI kökeni ve `needs_review` korunur; etiketli olmak insan doğrulaması değildir.

Arkadaşların yeni 600'leri `etiketlenecek/bora/` ve `etiketlenecek/emir/` altındadır.
Buradaki kaynak önerileri görsel etiket değildir. ZIP paketleri yereldir ve Git tarafından yok sayılır;
repo üzerinden modelle çalışmak ZIP gerektirmez. Tamamlanınca ortak tablolara eklenir,
mevcut 1.200'lük kişisel seçimin üzerine tekrar yeni seçim eklenmez.

`inceleme/omer/` önceki ortak kontrolü, `inceleme/bora/` ve `emir/` ekip düzeltmelerini tutar.
Ömer'in yeni görsel geçişinin kapsamı `etiketli/omer/new600_summary.json` içindedir.
`raw/` kaynak mağaza kayıtları ve fotoğraflardır. `annotations/`, `combined/` ve
`snapshots/pilot_v1/` eski pilotun çalışmakta olan eğitim/sonuç doğrulama kayıtlarıdır.
Model talimatı: `docs/annotation_review_prompt.md`.
