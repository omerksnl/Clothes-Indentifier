# Ortak veri için ekip promptu

Bora `BEN = bora`, Emir `BEN = emir` seçerek aşağıdaki metni modeline verir.

---

BEN = bora veya emir

CS423 kıyafet etiketleme projesinde ortak veri üzerinde çalışıyoruz.
Herkesin ilk 600'üne yeni 600 eklendi: toplam 3.600 farklı ürün, kişi başına 1.200 seçim.
Yeni eklerin her biri altı türden 100'er ürün içerir. Ömer'in 1.197 fotoğrafı etiketli, 3'ü dışlanmış;
Bora ve Emir'in 600'er eski fotoğrafı etiketli, 600'er yeni fotoğrafı etiketlenmeyi bekliyor.
Bu sayılar doğruluk onayı değildir.

Bu turdaki görevim bana atanmış sorunları düzeltmek, önceki kişinin yeni teslimini incelemek
ve bana önceden ayrılmış yeni 600'ü etiketlemek. Yeni ürün seçme; aynı 600'ü tekrar teslim etme.
Ücretli API veya eğitim çalıştırma. Yalnız rapor hazırlayıp düzeltmeleri Ömer'e bırakma.

Önce `data/README.md`, `docs/data_labeling.md`, `docs/etiketleme_rehberi.png`,
`data/inceleme/omer/ozet.md` ve `data/inceleme/omer/bulgular.csv` dosyalarını oku.

## Ortak çalışma dosyaları

- `data/etiketli/labels.csv`: güncel ortak etiketler. Düzeltmeleri burada yap.
- `data/etiketli/selection.csv`: 3.600 seçimin ürün, fotoğraf, kaynak, SHA-256 ve ilk etiketleyen bilgisi.
- `data/etiketli/dataset_index.csv`, `excluded_photos.csv`: seçim/dışlama hesabı.
- `data/etiketli/review_queue.csv`: ortak inceleme kuyruğu.
- `data/etiketli/scrape_corrections.csv`: ortak kaynak düzeltme önerileri; ham mağaza tablolarına otomatik uygulanmaz.
- `data/etiketli/manifest.json`: ortak çalışma durumu ve ilk teslimlerin hash bilgileri.

`data/etiketli/omer/`, `bora/`, `emir/` içinde herkesin 1.200'er seçim/görev kaydı vardır.
İlk 600 eski teslim, son 600 yeni ektir. Kişisel `labels.csv` ortak tablodaki ilgili kişiye ait
etiketlerin görünümüdür; henüz etiketlenmeyen fotoğraflara sahte satır eklenmez.
Ortak düzeltmeleri eski bir kişisel dosyayla ezme. Düzeltme sonrası ortak tabloyu ve ilgili kişinin
CSV/Label Studio görünümünü, indeksini ve manifestini aynı duruma getir.
`ai_labels.csv` ilk 600'ün orijinal AI teslimidir. Ömer'in ek ilk geçişi `new600_ai_labels.csv`
içindedir; bu ilk teslim dosyalarını değiştirme. Kendi yeni 600'ümün ilk AI çıktısını da ayrı koru.
`retailer-seed-unreviewed` tahminleri kaynak önerisidir; görsel etiket veya insan onayı değildir.

## Yeni 600'ler ve inceleme sırası

| BEN | İncelenecek yeni önceki teslim | Etiketlenecek kendi yeni 600'üm |
| --- | --- | --- |
| bora | Ömer'in `selection.csv` dosyasının son 600'ü | `data/etiketlenecek/bora/` |
| emir | Bora'nın yeni 600'ü, tamamlandıktan sonra | `data/etiketlenecek/emir/` |

Önce ilgili kişinin mevcut 1.200'lük seçim dosyasındaki yeni fotoğraf kimliklerini belirle.
İnceleme bütün 600'ü yeniden etiketlemek değildir: kuyruğa, çelişkilere ve gerçek görsel
kontrole odaklan; hangi fotoğrafa gerçekten baktığını kaydet. Ömer yeni 600'ün tamamını
30 adet 20'li görsel sayfasında görüntüledi: 599 etiketli, 1 çoklu kıyafet görseli dışlanmış.
Kısmi/belirsiz özellikler ve çizilmeyen bölgeler korunur; insan doğrulaması değildir.

Emir: Bora'nın yeni 600'ü henüz etiketlenmediyse incelemeyi yapılmış sayma. Kendi ayrılmış
600'ümü bağımsız etiketleyebilirim; Bora hazır olduğunda bekleyen incelemeyi ayrıca tamamlarım.
Önceki 35 tutarlılık bulgusunun atanmış kısmını da aşağıdaki gibi düzelt.

Kendi yeni 600'ümdeki her fotoğrafı gerçekten aç. Tür, yaka, kol/paça, desen, süsleme,
kapüşon ve kumaş görünümünü görselden değerlendir; fit ve lif yüzdeleri yalnız kaynaktan gelir.
Kaynak sınıfını veya ürün başlığını bütün görsel etiketler için cevap anahtarı gibi kopyalama.
Fotoğraftan doğrulanmamış kutu şablonu üretme. Renk RGB'sini seçtiğim gerçek hedef noktadan örnekle.
Süre sınırında netleşmeyeni `unknown`/`not_visible` ve inceleme kaydıyla bırak.
Görselde tek hedef seçilemiyorsa gerekçeli dışla; 600 etikete ulaşmak için veri uydurma.
Seçim 100'er kaynak türü içerir; düzeltme sonrası gerçek tür sayıları sırf kotayı korumak için zorlanmaz.

Yeni 600'ü tamamlayınca yalnız bu kimliklerin yeni etiketlerini ortak dosyalara ekle;
başka kişinin satırlarını veya ilk 600'ün uygulanmış düzeltmelerini silme.
`selection.csv` zaten 3.600 ürün, kişi seçimleri zaten 1.200 ürün: seçimleri ikinci kez ekleme.
`dataset_index.csv` durumlarını güncelle; etiketli/dışlanmış/bekleyen hesabı 3.600'ü kapatsın.
Kişisel `labels.csv` ve 1.200 görevlik Label Studio görünümünü ortak etiketlerden eşitle;
yeni 600'ün `new600_ai_labels.csv` ilk çıktısını ve model adını koru.
`data/etiketlenecek/BEN/` tamamlandıktan sonra hâlâ bekliyor gibi bırakılmasın;
kaynak görevi/bağlamı kişisel 1.200'lük dosyada korunduğu doğrulanmadan dosya silme.

## Bana atanmış sorunlar

`bulgular.csv` içinden yalnız `responsible = BEN` satırlarını al. Bunlar inceleme
adaylarıdır; satır sayısını hatalı fotoğraf sayısı veya model doğruluk oranı sayma.

Bora:

- Ömer setinde değişiklik kaydına geçmiş özellikler için açık kalmış 9 kuyruk kaydı var.
  Örneğin `mango_27037165_6d3619061b` türü artık `tshirt`, fakat eski tür belirsizliği kuyrukta.
  Tekrar kontrol et; çözülmüşse ortak kuyruktan kaldır, devam ediyorsa güncel gerekçe yaz.
- Ömer setindeki 9 kaynak önerisi güncel etiketlerle uyuşmuyor. Eski tür önerisi `unknown`
  iken çalışma etiketi `tshirt`; `lcw_w6ko52z8_9c8d101856` süsleme önerisi `["floral"]`
  iken güncel etiket `["none"]`. Ham kaynaklara dokunmadan ortak öneri listesini uzlaştır.
- Kendi setindeki `lcw_w6fi99z8_06b4379654` için CSV `decoration=["text"]`, teslimdeki
  Label Studio genel seçimi `["text","logo"]`. Fotoğrafı açıp doğru değeri belirle;
  kaynak önerisini ve ortak etiketi buna göre tutarlı hale getir. Bu, logo ekleme talimatı değildir.

Emir:

- Bora setinde yaptığın incelemeden sonra 15 kaynak önerisi eski değerde kalmış:
  14 `hood=absent` önerisi çalışma etiketindeki `not_visible` ile uyuşmuyor;
  `lcw_w6lg21z8_41582ffb30` kumaş önerisi hâlâ `fleece_fuzzy`, çalışma etiketi `smooth`.
  Görünmezlik kaynak tablosunda `unknown` olabilir. Bu durum ham kaynağın iddiasını
  fotoğraftan silme gerekçesi değildir. Öneri gerekli değilse kaldır; gerekiyorsa
  kanıta göre düzelt ve durum farkını açıkla.
- İlk 600'ünün önceki bağımsız kontrolü 12 fotoğraflık örneklemdi; bütün eski seti
  doğrulanmış sayma. Ömer'in yeni kendi 600'ü üzerindeki geçişi bundan ayrı bir çalışmadır.

## Düzeltme kuralları

Görsel etiket değişecekse ilgili fotoğrafı gerçekten aç. İstatistiksel bayrak,
kaynak sınıfı, ürün adı veya önceki modelin yorumu tek başına görsel kanıt değildir.
Kuyruk/kaynak önerisi uzlaştırmasında doğru etiketi eski yardımcı dosyaya uydurmak için bozma.
`unknown`, `not_visible`, `not_applicable` durumlarını ayır; belirsizi zorlamadan açık bırak.
Fotoğraf başına yaklaşık 30 saniye, zor örneğe en fazla 20 ek saniye ayır;
ölçmediğin süreyi ölçülmüş gibi yazma. Yakın çekimde görünen alanları koru.

Rehberdeki kurallar:

- `tshirt` polo içerir; `trousers` jeans içerir. Elastik bel tek başına `sweatpants` kanıtı değildir.
- Yaka açıklığı ve yaka yapısı ayrı. Ön görünümde ense/sırt kapalıysa kapüşon yokluğu çıkarımı yapma.
- Kol kutusu rehberdeki referans kutusudur. Paça kutusu ayakkabıyı kapsamaz.
- `button_zip` ve `drawstring` birlikte olabilir; `pull_on` başka kapanışla birleştirilmez.
  Elastik büzgü ve ütü izi pili değildir.
- En fazla üç ana renk, önem sırasıyla; ten, arka plan ve ayrı iç katmandan örnekleme.
  Kumaş görünümü dış ana yüzeyden alınır; kıvrılan paçanın iç astarıyla karıştırılmaz.
- Fit ve lif yüzdeleri kaynaktan gelir; fotoğraftan yüzde uydurma.
- Bir özellik için birden çok bölge varsa genel çoklu etiketleri bütün bölgelerle
  birlikte değerlendir. İlk bölgedeki etiketi bütün fotoğrafın etiketi sayma.

## Teslim ve kontrol

Ortak `labels.csv` dosyasındaki mevcut sütunları koru. `labeler`, `annotator`, `model`
ilk etiketin kökenidir; kendi adına çevirme. Yalnız gerçekten incelediğin/değiştirdiğin
özelliklerde `reviewer` alanını güncelle. AI incelemesi insan doğrulaması değildir;
otomatik `verified` yazma.

`data/inceleme/BEN/degisiklikler_ortak.csv` dosyasına
`photo_id,feature,old_value,new_value,reason,reviewer` alanlarıyla kayıt ekle;
geometri değiştiyse eski/yeni koordinatları da yaz. Eski inceleme kayıtlarını silme.
`data/inceleme/BEN/ozet_ortak.md` içine gerçekten incelenen kapsamı, düzelenleri ve
kalan belirsizlikleri kısa yaz. `bulgular.csv` geçmiş kontrolün kaydıdır; bulguları
sessizce silmek yerine kendi özetinde hangi bulgunun çözüldüğünü belirt.

Ortak manifestin `labels_sha256` ve güncel `input_sha256` alanlarını ilgili dosyaların
LF satır sonuyla hesaplanmış son SHA-256 değerleriyle eşitle. `initial_delivery_sha256`
geçmiş teslimin kanıtıdır; değiştirme. Kişi manifestinin `current_labels_sha256` ve
`task_sha256` alanlarını da güncelle. Etiketli/dışlanmış/bekleyen sayıları değişince
manifest ve indeks hesabını eşitle. Seçim kimliklerini değiştirme.

Basit kontroller: CSV/JSON okunabilirliği, 3.600 seçimin durum hesabı, ürün/fotoğraf
tekrarları, izinli etiketler, koordinat sınırları, seçim dışına taşma ve değişiklik
kayıtlarının tutarlılığı. Başka kişinin düzeltmelerini ezme. Push öncesi remote
çalışmayı alıp çakışmaları kayıpsız birleştir; CSV çakışmasında bir tarafı topluca seçme.
Commit/push için kullanıcı talimatını izle.

Bu tur tamamlandıktan sonra 3.600 seçimin tamamı etiketli veya gerekçeli dışlanmış
olmalıdır. Daha fazla veri yalnız ayrıca istendiğinde, ortak seçimin tamamı dışlanarak seçilir.
Önceki seti incelemek ürün sayısını artırmaz. Özellikle eşofman altı için bu tur eldeki
kullanılabilir stoğu tüketti; sonraki seçimde eksik türü başka türle doldurma veya aynı ürünü
tekrar seçme, yeni veri toplanması gerektiğini bildir.
