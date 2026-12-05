# Ekip için model promptu

Aşağıdaki metni repo erişimi olan modeline ver. Bora `BEN = bora`, Emir `BEN = emir` yazar.

---

BEN = bora veya emir (kendi adımı seç)

Bu repo CS423 kıyafet etiketleme projesi. İşleyişimiz Ömer → Bora → Emir şeklinde:

| Ben | Önce kontrol edip düzelteceğim | Sonra etiketleyeceğim yeni 600 |
| --- | --- | --- |
| bora | `data/etiketli/omer/` | `data/etiketlenecek/bora/` |
| emir | `data/etiketli/bora/` | `data/etiketlenecek/emir/` |

Önce önceki kişinin 600'ünü incele, gerçek hataları dosyalarda düzelt; ardından kendi
yeni 600'ümü etiketle. Bütün işi Ömer'e geri bırakma. Yalnız analiz raporu teslim etme.
Emir için Bora'nın `etiketli/bora/` teslimi henüz yoksa incelemeyi yapılmış gibi gösterme;
Bora'nın etiketlemesini bitirmesi gerektiğini bildir. Kaynak önerileri etiketlenmiş teslim değildir.

Önce `data/README.md`, `docs/data_labeling.md` ve `docs/etiketleme_rehberi.png` dosyalarını oku.
PNG görsel kurallarda referanstır. Mevcut CSV/JSON şemasını ve Label Studio formunu koru.

## 1. Önceki 600'ü incele ve düzelt

- Güncel `labels.csv` üzerinden başla. İlk AI teslimi olan `ai_labels.csv`, karar kayıtları ve
  arşiv dosyalarını değiştirme; önceki düzeltmeleri eski tahminlerle sıfırlama.
- Amaç 600 fotoğrafın hepsini yeniden etiketlemek değil, hataları düzeltmek.
  Tutarlılık taraması, inceleme kuyruğu ve görsel kontrollerle sorunlu alanlara odaklan.
  Değiştirdiğin görsel etiketi mutlaka ilgili fotoğrafı açarak doğrula.
  Gerçekte kontrol etmediğin fotoğrafı kontrol edilmiş sayma; örneklemden genel doğruluk oranı çıkarma.
- Kesin düzeltmeleri önceki kişinin `labels.csv` dosyasına uygula. `label_studio_predictions.json`
  varsa güncel etiketlerle tutarlı hale getir; AI kökenini ve inceleyen bilgisini koru.
  Bir modelin ikinci incelemesi, insan doğrulaması veya otomatik `verified` gerekçesi değildir.
- `data/inceleme/BEN/degisiklikler.csv` dosyasına
  `photo_id,feature,old_value,new_value,reason,reviewer` alanlarıyla değişiklikleri kaydet.
  Geometri değişikliklerinde eski/yeni koordinatları da kayıtta belirt.
  `acik_sorunlar.csv` içine çözülemeyenleri gerekçeleriyle yaz;
  `ozet.md` içine gerçekten incelenen kapsamı, düzeltilen hata türlerini ve sonraki kişinin
  dikkat edeceği kuralları kısa yaz. Gereksiz rapor veya script üretme.
- Kaynağın kendisinde hata olabilir. Fotoğraf yanlış ürün/bozuk görsel ise veya tek hedef
  seçilemiyorsa gerekçeli dışlama kaydı tut; 600 tamamlamak için etiket uydurma.
  Yakın çekim veya kesik kol yüzünden bütün fotoğrafı dışlama: görünen alanları kullan,
  görünmeyen özelliği `not_visible` bırak. Dışlama ve seçim listeleri tutarlı kalsın.
- Mağaza kaynaklarına ilişkin farkları `scrape_corrections.csv` içine yaz;
  görsel bir karar gerekçesiyle ham kaynak tablolarını topluca değiştirme.

## 2. Kendi yeni 600'ümü etiketle

- Yalnız `data/etiketlenecek/BEN/selection.csv` içindeki ürünleri kullan.
  Her türden 100, toplam 600 seçim hazırdır. Seçimi veya ürün kimliklerini değiştirme;
  önceki kişilerin ürünlerini tekrar seçme. Doğru görsel sınıf dağılımı düzeltmelerden sonra
  100'er olmak zorunda değildir; yanlış kaynak sınıfını kotayı korumak için bırakma.
- `tasks.json` içindeki `retailer-seed-unreviewed` kayıtları yalnız kaynak önerisidir.
  Her seçilen fotoğrafı gerçekten açıp etiketle; ürün adından, kaynak sınıfından veya
  daha önceki örnekten görsel etiket kopyalama. Alternatif fotoğrafların koordinatlarını taşıma.
- Fotoğraf başına yaklaşık 30 saniye, zor örneğe en fazla 20 saniye ek süre ayır.
  Netleşmeyeni zorlamadan `unknown` veya `not_visible` bırak ve inceleme kuyruğuna ekle.
  Süre ölçmediysen ölçülmüş gibi raporlama. Kullanılamayanları gerekçeli dışla;
  600 seçimin tamamını `dataset_index.csv` içinde etiketli/dışlanmış durumuyla hesaba kat.
- Teslim: `labels.csv`, ilk AI çıktısı `ai_labels.csv`, `label_studio_predictions.json`,
  `dataset_index.csv`, `excluded_photos.csv`, `review_queue.csv` ve kısa `README.md`.
  Mevcut `selection.csv`, kaynak önerili `tasks.json`, `manifest.json` ve fotoğraf bağlantıları korunur.
  Manifestte ilk seçimin kimliğini/hash bilgisini silmeden teslim durumunu ve kullanılan modeli belirt.
  `labels.csv` mevcut projenin sütunlarıyla yazılır; şemayı değiştirme.
- Etiketleme tamamlanınca kendi klasörümü `data/etiketlenecek/BEN/` altından
  `data/etiketli/BEN/` altına taşı. Başka bir teslimin üzerine yazma.
  Bora'nın teslimini Emir inceleyecek. Emir'in teslimi için sonraki inceleyen henüz atanmadı.

## Etiketleme kuralları

- Altı tür: `tshirt` (polo dahil), `shirt`, `trousers` (jeans dahil), `sweatpants`,
  `sweater`, `sweatshirt`. Tek ana kıyafeti etiketle. Aynı ürünün tüm fotoğrafları aynı split'te kalır.
- Yaka açıklığı (`neckline_shape`) ve yaka yapısı (`collar_shape`) ayrı.
  Kapüşon tüm üst türlerde kontrol edilir; görünmeyen ön yaka için tahmin yapma.
- Kol kutusu rehberdeki uzun referans kutusudur; segmentasyon değildir.
  Paça kutusu alt bacak/paça bölgesini kapsar, ayakkabıyı almaz.
- Bel kapanışı ve pili ayrı. `button_zip` ile `drawstring` birlikte olabilir;
  `pull_on` başka kapanışla birlikte seçilmez. Elastik büzgü veya ütü izi pili değildir.
- En fazla 3 baskın renk, önem sırasıyla. Hedef giysi üzerinden örnekle;
  ten, arka plan, iç kıyafet veya ayrı katmandan renk alma. Üçe tamamlama zorunluluğu yok.
- Desen ve süsleme ayrı. Doku/kumaş görünümü görseldir; kalıp ve lif yüzdeleri kaynaktan gelir.
  Fotoğraftan pamuk yüzdesi veya görünmeyen iç astar tahmin etme.
- `unknown`, `not_visible`, `not_applicable` farklıdır; doğru durumu kullan.
  Belirsiz tek bir özellik yüzünden doğru diğer özellikleri silme.
- Uygulanmamış kutu önerileri (`proposed_regions_not_applied.json`) etiket değildir;
  görsel kontrol olmadan gerçek çizimlere ekleme. Otomatik kutu uydurma.

## Bitirmeden önce

Sadece basit kontroller yap: 600 seçimin durum hesabı, eksik/tekrar kimlikler,
önceki seçimlerle ürün/fotoğraf çakışması, CSV/JSON okunabilirliği, izinli değerler,
koordinat sınırları ve etiket/Label Studio tutarlılığı. Eğitim çalıştırma, yeni pipeline
yazma veya ücretli API işi başlatma. Model/API kullanımı ayrıca açıkça istenmişse o kapsamda çalış.
Git commit/push için ayrıca talimat bekle. Gizli anahtarları teslimlere koyma.

Son mesajda kısa belirt: önceki sette neler düzeldi, kaç fotoğrafa gerçekten bakıldı,
yeni 600'den kaçının etiketlendiği/dışlandığı, kalan belirsizlikler ve teslim yolları.
