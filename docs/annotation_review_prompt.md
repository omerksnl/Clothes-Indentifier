# Ortak veri için ekip promptu

> **8 Aralık güncellemesi:** Yeni 600'lerin etiketlemesi tamamlandı. Şu anki görevler
> [Ömer](inceleme_gorevleri/omer.md), [Bora](inceleme_gorevleri/bora.md) ve
> [Emir](inceleme_gorevleri/emir.md) için ayrı yazıldı. Bu aşamada kendi kişi promptunu
> kullan. Aşağıdaki 20261207 ilk teslim promptu süreç geçmişidir; bitmiş etiketlemeyi tekrar başlatma.

Bora `BEN = bora`, Emir `BEN = emir` seçerek aşağıdaki metni modeline verir.

---

BEN = bora veya emir
TUR = 20261207

CS423 kıyafet etiketleme projesinde 20261207 turunu tamamlıyoruz.
Herkesin ilk 1.200 ürününe farklı yeni 600 eklendi: toplam 5.400, kişi başına 1.800 seçim.
Ömer'in yeni 600'ünde 597 AI etiketli fotoğraf ve 3 gerekçeli dışlama var.
Bora ve Emir'in bu turdaki 600'er fotoğrafı henüz etiketlenmedi.
Önceki 3.595 etiketli fotoğraf ekip AI incelemesinden geçti; hepsini yeniden
needs_review yaptırma. Bu turdaki yeni teslimlerin incelemesi ayrıca tamamlanacak.

Görevim önceki kişinin bu tur teslimini görsel olarak incelemek, gereken düzeltmeleri
uygulamak ve kendi ayrılmış yeni 600'ümü etiketlemek. Yalnız rapor hazırlayıp bırakma.
Yeni ürün seçme, eski 1.200'ü yeniden teslim etme; ücretli API veya eğitim çalıştırma.
Mevcut kodu kullan; gereksiz script/test üretme. Çalışırken kısa durum bilgileri ver.

Başlamadan remote durumu, yerel değişiklikleri ve manifestleri kontrol et.
Başkasının çalışmasını silme veya otomatik reset/stash yapma. Yukarıdaki sayılar tur
başlangıcıdır; güncel sayıları dosyalardan hesapla, sonraki teslimlerin üstüne yazma.
Tamamlanmış işe yeniden başlama: görev kapsamını photo_id ile sabitle ve kalanlardan devam et.

Önce `data/README.md`, `docs/data_labeling.md`, `docs/etiketleme_rehberi.png` ve
`data/inceleme/omer/ozet_20261207.md` dosyalarını oku.

## Dosyalar ve sıra

Ortak güncel kaynak `data/etiketli/` kökündeki `labels.csv`, `selection.csv`,
`dataset_index.csv`, `excluded_photos.csv`, `review_queue.csv`,
`scrape_corrections.csv` ve `manifest.json` dosyalarıdır.
Kişisel `omer/`, `bora/`, `emir/` klasörleri ortak verinin 1.800 kayıtlık görünümüdür.
Kişisel `selection.csv` sırasındaki 1200:1800 aralığı yeni turdur; kimlikleri buradan belirle.
Bekleyen klasör kaldırılmışsa kişisel görev/manifest ve tur kayıtlarından devam et.
İlk 1.200'ün uygulanmış düzeltmelerini ve diğer kişilerin satırlarını koru.

| BEN | İncelenecek teslim | Etiketlenecek kendi yeni görevlerim |
| --- | --- | --- |
| bora | Ömer'in 20261207 yeni 600'ü | `data/etiketlenecek/bora/` |
| emir | Bora'nın 20261207 yeni 600'ü, tamamlandığında | `data/etiketlenecek/emir/` |

Emir: Bora hazır değilse kendi 600'ümü etiketleyebilirim; Bora incelemesini bekliyor
olarak kaydederim ve teslim gelince tamamlarım. Ömer daha sonra Emir'in yeni teslimini inceler.
Önceki tur raporlarındaki düzeltilmiş bulguları yeni görev listesi gibi tekrar uygulama.

## Görsel inceleme ve etiketleme

Önceki teslimi incelemek bütün etiketleri baştan yazmak değildir. Kuyruk, çelişkiler,
kaynak önerileri ve gerçek görsel kontrole odaklan; incelediğim fotoğraf/özellik kapsamını kaydet.
Görsel etiketi değiştirmeden önce fotoğrafı aç. İstatistiksel bayrak, ürün adı veya
önceki modelin yorumu tek başına görsel kanıt değildir. Dışlamaları da gerekçeleriyle kontrol et.
Kısmi örnek kontrolünü bütün 600'ün incelenmesi gibi sunma. Doğru etiketleri koru;
tekrarlayan hata varsa nedenini ve sonraki turda uygulanacak genel kuralı raporla.

Kendi yeni 600'ümde her fotoğrafı gerçekten görüntüle. Tür, yaka, kol/paça, desen,
süsleme, kapüşon ve kumaş görünümünü görselden değerlendir. Fit ve lif yüzdeleri kaynaktan gelir.
Toplu görsel sayfaları kullanılabilir; küçük/belirsiz ayrıntıları orijinal görüntüden
yakınlaştır. İzinli değerleri `src/annotation/schema.py` üzerinden doğrula.
`retailer-seed-unreviewed` tahminleri görsel etiket veya inceleme onayı değildir.

Bu tur beş kaynak türünden 120'şer ürün, 300 kadın/300 erkek içerir; yeni sweatpants yoktur.
Bu dağılım stok nedeniyle kullanıcı tarafından onaylandı. Doğru görsel sınıfları kotaya zorlama.
Kaynak sınıfını bütün görsel alanlar için cevap anahtarı gibi kopyalama.

- `tshirt` polo, `trousers` jeans içerir. Elastik bel tek başına sweatpants kanıtı değildir.
- Yaka açıklığı/yapısı ayrıdır. Kapalı ense/sırttan kapüşon yokluğu çıkarma.
- `button_zip` ve `drawstring` birlikte olabilir; `pull_on` başka kapanışla birleştirilmez.
  Elastik büzgü ve ütü izi pili değildir.
- En fazla üç ana renk, önem sırasıyla. Gerçek hedef kumaş noktası seçip RGB'yi
  orijinal görüntüden örnekle; ten, arka plan, boyun boşluğu ve ayrı iç katmanı renk sayma.
  Küçük desen rengini seçerken noktayı yakınlaştırarak kontrol et.
  Nokta bindirmeleriyle son kontrol yap; gereksiz ikinci/üçüncü renk ekleme.
- Rehberdeki kol referansını kullan; paça kutusuna ayakkabıyı katma.
  Fotoğrafta doğrulanmamış şablon kutular üretme. Birden çok bölge varsa genel
  çoklu etiketler tüm bölgelerle tutarlı olsun; ilk bölgeyi bütün fotoğraf sayma.
- `unknown`, `not_visible`, `not_applicable` ayrıdır. Zorlamadan belirsiz bırak;
  eksik bölgeyi inceleme kuyruğuna kaydet. Tek hedef seçilemiyorsa gerekçeli dışla.

Fotoğraf başına yaklaşık 30 saniye, zor örneğe en fazla 20 ek saniye hedefle;
ölçmediğim süreyi ölçülmüş gibi yazma. 600 etikete ulaşmak için veri uydurma.
Kaynak düzeltme önerilerini güncel etiketlerle uzlaştır; doğru etiketi eski yardımcı
dosyaya uydurmak için bozma. Ham mağaza tablolarını otomatik değiştirme.

## Kaydetme ve teslim

Yeni etiketleri yalnız bu tur kimlikleri için ortak tablolara ekle. Seçimler zaten
5.400 ve kişi başına 1.800; tekrar seçim ekleme. Kendi yeni ilk AI çıktımı
`data/etiketli/BEN/ai_labels_20261207.csv` olarak koru. Geçmiş `ai_labels.csv` ve
`new600_ai_labels.csv` ilk teslimlerini değiştirme. Mevcut CSV sütunlarını koru.
Bu turun ilk çıktı dosyası zaten varsa üzerine yazma; inceleme düzeltmeleri ortak güncel dosyalara gider.

`labeler`, `annotator`, `model` ilk etiketin kökenidir; kendi adıma çevirme.
Yalnız gerçekten incelenen özelliklerin `reviewer` alanını güncelle; otomatik
human_verified/verified yazma. AI çapraz inceleme insan doğrulaması değildir.
`data/inceleme/BEN/degisiklikler_20261207.csv` içine
`photo_id,feature,old_value,new_value,reason,reviewer` ile değişiklik kaydı yaz;
geometri değiştiyse eski/yeni koordinatları ekle. Eski kayıtları silme.
`ozet_20261207.md` içinde gerçekten görüntülenen kapsamı, düzeltmeleri, dışlamaları
ve kalan belirsizlikleri kısa belirt. Bölgesiz/kısmi etiketleri eksiksiz doğrulanmış gibi sunma.
Değiştirmeden kontrol edilen fotoğraflar da kapsam kaydında yer alsın; hangi fotoğrafın
hangi özelliklerinin incelendiği anlaşılır olsun. Ölçülmeyen süre veya görüntülenmeyen fotoğraf uydurma.

Ortak indeks, dışlamalar, kuyruk ve kaynak önerilerini güncelle. İlgili kişisel CSV,
1.800 görevlik Label Studio görünümü ve manifesti ortak kökle eşitle.
Bekleyen görev klasörü tamamlandıysa bekliyor gibi bırakma; kaynak bağlamı ve görevlerin
kişisel klasörde korunduğunu doğrulamadan dosya silme.

Manifestlerin güncel hash'lerini LF satır sonuyla yeniden hesapla: ortak
`labels_sha256`, `input_sha256`; kişisel `current_labels_sha256`, `task_sha256`.
`initial_delivery_sha256` geçmiş kanıttır, değiştirme.
`review_status.json` eski 3.595 fotoğraf için scoped `photo_fingerprints` tutar;
yeni bir teslimi incelemek diğer henüz incelenmemiş fotoğrafları onaylamaz.
Tüm dosyayı onaylayan hash'i yenileyerek bekleyen teslimleri topluca reviewed yapma.
Bu turun inceleme kapsamını raporla; tamamlanan fotoğrafların fingerprint kaydı
yalnız tam görsel hedef kontrolü gerçekten biten fotoğraflar için mevcut `load_records`/
`digest` biçimiyle güncellenir. Kısmi inceleme fotoğrafın tamamını onaylamaz.
Hedefi değişen eski inceleme geçerli sayılmaz; değişiklikten sonra tekrar kontrol
etmeden yeni fingerprint üretme. İnceleme tarih/kapsamını açık tut; benim yeni
etiketlerim sonraki kişinin incelemesini bekler.

Basit kontrol: CSV/JSON okunabilirliği, 5.400 seçimin durum hesabı, ürün/fotoğraf
tekrarları, izinli değerler, koordinat sınırları, RGB noktalarının hedefe düşmesi,
seçim dışına taşmama ve kişisel/ortak dosyaların tutarlılığı. Başka kişinin düzeltmesini ezme.
İşlem öncesi/sonrası kimlik ve satır farklarını kontrol ederek veri kaybı olmadığını doğrula.
Push öncesi remote değişikliklerini al; CSV çakışmasında bir tarafı topluca seçme.
Bu görev kapsamındaki değişiklikleri commit edip pushla. Son mesajda commit'i,
kendi yeni 600'ümün etiketli/dışlanmış/bekleyen sayılarını, önceki teslimde gerçekten
incelenen kapsamı, düzeltme sayısını ve kalan işleri bildir. Sonraki kişiye aktarılacak
genel hata örüntülerini de kısa yaz.

İki yeni teslim de bitince 5.400 seçimin tamamı etiketli veya gerekçeli dışlanmış olmalı.
İncelemek ürün sayısını artırmaz. Daha fazla ürün yalnız ayrıca istendiğinde seçilir.
