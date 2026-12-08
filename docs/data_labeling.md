# Veri düzeni ve etiketleme yöntemi

Güncel görsel referans: [Etiketleme rehberi](etiketleme_rehberi.png).
Son kurallar bu PNG üzerinden uygulanır; draw.io kaynakları yalnızca yerelde tutulur.

Güncel ortak çalışma `data/etiketli/` kökündedir: 5.400 farklı ürün,
5.392 etiketli fotoğraf, 8 dışlama ve 0 bekleyen etiketleme. Kişi başına 1.800 seçim var.
20261207 yeni 600'ler mevcut stoktan beş tür × 120 ürün içerir; yeni sweatpants yoktur.
Kişisel seçimde 1200:1800 aralığı bu turdur; etiketlenmeyene sahte satır eklenmez.
`labels.csv` ilk beş sütuna ek `source,product_id,labeler,annotator,model,reviewer` kökenini korur.
Ortak kök güncel kaynaktır; kişisel CSV/Label Studio görünümü değişiklik sonrası eşitlenir.
Geçmiş `ai_labels.csv` ve `new600_ai_labels.csv` korunur; yeni ilk çıktı
`ai_labels_20261207.csv` adını taşır. Önceki 3.595 fotoğrafın AI ekip incelemesi
fotoğraf bazlı parmak izleriyle korunur. Ömer'in 597 yeni fotoğrafını Bora, Emir'in
600 yeni fotoğrafını Ömer inceledi; toplam 4.792 geçerli AI incelemesi var.
Bora'nın yeni 600'ünün tam görsel incelemesi Emir'in görevinde kalır.
Etiketli olmak insan onayı değildir. Talimat: [ekip promptu](annotation_review_prompt.md).

## Tabloların görevleri

Eski Zara pilotunun birleşik veri şeması `data/combined/` altında; yeni 600’lük devirler yukarıdaki klasörlerde tutulur. Ürün, fotoğraf, özellik değeri ve çizilen
bölge farklı kayıtlar. Aynı ürünün ön ve arka fotoğrafı aynı ürün kimliğine,
farklı fotoğraf kimliklerine sahip olur.

| Dosya | Bir satırın anlamı | Temel alanlar |
| --- | --- | --- |
| `products.csv` | Mağazadaki bir ürün ve kaynaktan alınan bilgiler | `source`, `product_id`, `product_url`, `scraped_*`, `material_composition` |
| `product_labels.csv` | Bir ürünün gözden geçirilmiş türü, kalıbı veya kumaş içeriği | `source`, `product_id`, `feature`, `label`, `status`, `annotator`, `model`, `reviewer` |
| `photos.csv` | Bir ürünün bir fotoğrafı | `photo_id`, `source`, `product_id`, `image_url`, `image_path`, `image_view`, `presentation`, `target_bbox` |
| `labels.csv` | Fotoğrafta bir özellik için verilen tek genel değer | `photo_id`, `feature`, `label`, `status`, `annotator`, `model`, `reviewer` |
| `regions.csv` | Fotoğraf üzerinde çizilen bir bölge ve o bölgenin etiketi | `region_id`, `photo_id`, `feature`, `label`, `coords`, `status`, `annotator`, `model`, `reviewer` |

`source + product_id`, ürün tablolarının ortak anahtarı. Fotoğraf ve görsel
etiketler `photo_id` ile birleşir. Bir fotoğraftaki tek özellik için birden fazla
bölge çizilebilir. Örneğin iki kol veya iki paça iki bölge olarak tutulur.
Genel özellik tablosunda yine bir `sleeve_length` veya `leg_shape` satırı vardır.
Çizilen kutunun koordinatları genel özellik satırında tekrarlanmaz.

`annotator`, ilk etiketi insanın mı AI'ın mı ürettiğini gösterir. `reviewer`,
sonraki açık incelemeyi kaydeder. İnsan ve AI'ın orijinal teslim CSV'leri
`data/annotations/submissions/shared/` ve `data/annotations/submissions/openai/`
altında ayrı durur. İlk teslimler değişmeden saklanır. Güncel insan ve AI etiketleri ayrı ayrı
`data/annotations/current/human_labels.csv` ve `ai_labels.csv` dosyalarındadır.
`scope`, ürün / fotoğraf / özellik / bölge ayrımını belirtir. Birleşik tablolar
bu iki güncel dosyadan üretilir; sonraki Label Studio teslimleri de bunları günceller.
`reviewer`, rehbere uyarlamayı yapanı gösterir. Yeni çizimler AI incelemesidir;
insan kaynaklı eski bir kayıt otomatik olarak yeni insan doğrulaması sayılmaz.

## Fotoğraf bilgileri

`image_view`, hedef kıyafetin hangi tarafının göründüğüdür. Değerleri `front`
(ön), `back` (arka), `side` (yan) ve `unknown` (belirsiz). Bir renk detayı veya
çok yakın çekim, yön belirlenemiyorsa `unknown` olur. Galerideki sıra numarası
yönü belirlemez.

`presentation`, kıyafetin nasıl sunulduğudur. Fotoğraf açısıyla bağımsızdır.

| Değer | Label Studio'daki ad | Kullanım |
| --- | --- | --- |
| `product_only` | Tek ürün görseli | Tek kıyafet görünür. Kişi, askı, cansız manken ve üzerine serildiği yüzey görünmez. Dekupe/ghost-mannequin görseller bu grupta olabilir. |
| `flat_lay` | Serili (flat lay) | Kıyafet bir zemin veya yüzey üzerine serilmiş olarak görünür. |
| `hanger` | Askıda | Kıyafeti taşıyan askı görünür. |
| `model` | Kişi üzerinde | Gerçek kişinin giydiği kıyafet. |
| `mannequin` | Cansız manken üzerinde | Görünür bir cansız mankenin giydiği kıyafet. |
| `unknown` | Belirsiz | Fotoğraftan sunum belirlenemiyor. |

Örnek olarak ön taraftan çekilmiş bir kişi fotoğrafı `front + model`, arka tarafı
gösteren tek ürün görseli `back + product_only` olabilir. Arka planın beyaz olması
tek başına sunum sınıfını belirlemez.

`target_bbox`, özellikle kişi üzerinde birden fazla kıyafet görünen fotoğraflarda
hangi ürünün hedef olduğunu gösterebilen isteğe bağlı dikdörtgendir. Mevcut
fotoğraflar için bu alan `null`. İleride kullanılacak koordinatlar bütün
fotoğrafa göre yüzde cinsindedir. Aynı ürüne ait bütün fotoğraflar eğitim/test
bölünmesinde birlikte tutulur.

## Özellikler nasıl etiketlenir?

Label Studio'nun yerleşimi ve mevcut araçları korunur. Aşağıdaki yöntemler veri
rehberidir. Formun içine uzun açıklamalar eklenmez.

| Özellik | Kapsam ve yöntem | Bölge |
| --- | --- | --- |
| Kıyafet türü | Altı sabit tür. Polo veya düğmeli yaka, tek başına tişörtü gömlek yapmaz. Ürün adı ve fotoğraf birlikte kontrol edilir. | Gerekmez. Ürün etiketi. |
| Kalıp | Mağazanın regular/slim/relaxed/oversize/loose bilgisi gözden geçirilir. | Gerekmez. Ürün bilgisi. |
| Kumaş içeriği | Yalnızca kaynaktaki lif ve yüzde bilgisi. Fotoğraftan yüzde tahmini yapılmaz. | Gerekmez. Ürün bilgisi. |
| Yaka açıklığı | Boynun geçtiği açıklığın biçimi. | Görünen açıklık işaretlenir. |
| Yaka tipi | Gömlek yakası, polo yaka, dik yaka gibi yakanın yapısı. Yaka açıklığından ayrı seçilir. | Varsa yaka yapısı işaretlenir. Yakasız için bölge gerekmez. |
| Kol boyu | Yalnızca üst giyim. Sıfır/kısa/dirsek/truvakar/uzun kol. | Rehberdeki gibi uzun referans kutusu. Kısa kolda kutu aşağı uzanabilir; bu bir segmentasyon maskesi değildir. |
| Paça tipi | Yalnızca alt giyim. Düz/daralan/geniş/İspanyol/balon/manşetli. | Görünen bacak veya paça bölgesi. Kol aracıyla paça işaretlenmez. |
| Pantolon boyu | Tam boy veya crop. | Genel seçim yeterli. Kol boyu alanı kullanılmaz. |
| Desen | Düz, çizgili, kareli, puantiyeli, melanj gibi yüzey deseni. | Deseni temsil eden bir alan. |
| Baskı ve süsleme | Yazı, çiçek, geometrik şekil, logo. Birden fazla değer birlikte olabilir. | Her görünen baskı/süsleme alanı. `none` için çizim gerekmez. |
| Kapüşon | Görünen kapüşon veya güvenilir yokluk. Arkada kalıyorsa fotoğraf etiketi görünmüyor olabilir. | Görünüyorsa kapüşon. |
| Kumaş görünümü | Ana dış yüzeyin görünür dokusu. Düz yüzey, örgü, fitil, kot, tüy, havlu gibi. Pamuk oranından görünüm çıkarılmaz. | Doku seçilebilen bir örnek alan. |
| Bel tipi | Düğmeli / fermuarlı, bağcıklı, kapamasız, diğer. Düğmeli / fermuarlı ve bağcıklı birlikte olabilir. Bel yüksekliği veya lastik yapısı ayrı sınıf değildir. | Görünen kapama ve bel bandı. Belirsiz / görünmüyor için bölge çizilmez. |
| Ön pile | Bel altındaki kumaş katı. Ütü çizgisi ve lastik büzgüsü pile değildir. | Var ise bel bandının altındaki kat; Yok / Belirsiz için bölge gerekmez. |
| Renk | En çok alan kaplayan en fazla üç ana renk. Sıralamayı etiketleyen kişi belirler. | Temiz bir iç noktadan RGB veya temsil edici bir alan. Ten, arka plan, düğme ve etiketi ana renk gibi örneklememek gerekir. |

Bir fotoğrafın yaka, kol veya paça için yeterli bilgi sağlamaması diğer
özelliklerinin kullanılmasını engellemez. Üst giyimde paça ve pantolon boyu,
alt giyimde yaka/kol/kapüşon `not_applicable` olur. Üst giyimde bel tipi ve ön pile de `not_applicable` olur.

Bir özelliğin birden fazla bölgesinde çelişen etiketler varsa çizimler korunur,
genel değer `unknown` ve inceleme durumu `needs_review` olur. Böylece aynı
özelliğin hem sınıf değeri hem bölge değerleri birbirine karışmaz.

## Renk ve koordinat biçimi

`labels.csv` içindeki `color` değeri fotoğrafın sıralı ana renklerini tek JSON
listesinde tutar. Örnek değer
`[{"priority":1,"rgb":[30,30,30]},{"priority":2,"rgb":[240,240,240]}]`.

`regions.csv`, her noktanın/bölgenin kendi RGB örneğini ve koordinatını korur.
Aynı önceliğe ait birden fazla örnek varsa genel renk değeri kanal medyanıyla
oluşturulur. RGB benzerliği, renklerin gerçekten iki ayrı ana renk olduğunu
kanıtlamaz. Benzer öncelikler inceleme kuyruğuna eklenir.

Koordinatlar bütün görüntüye göre 0–100 yüzde aralığında. Dikdörtgen biçimi
`{"type":"rectangle","bbox":[x,y,width,height]}`, nokta biçimi
`{"type":"point","point":[x,y]}`. Poligon ve elips kayıtları da korunur.
`null`, o özellik için çizim yapılmadığı anlamına gelir.

## Belirsizlik ve veri kontrolü

- `unknown`: değer belirlenememiş.
- `not_visible`: özellik bu fotoğrafta görünmüyor.
- `not_applicable`: özellik bu kıyafet türüne uygulanmıyor.
- `none`, `absent`, `collarless`, `sleeveless`: ilgili somut yokluk/sıfır kol
  sınıfı. Belirsizlik yerine kullanılmaz.
- `verified`, `needs_review`, `rejected`: inceleme durumu. AI üretimi, insan
  tarafından onaylanmadan `needs_review` olarak kalır.

`review_queue.csv` şüpheli renk, doku ve etiketsiz bölge kayıtlarını listeler.
`corrections.csv` değer değişikliklerini ve nedenlerini kaydeder. İnceleme
gerektiren bir kaydın varlığı diğer ürünlerin teslimini durdurmaz.

## 29 Kasım düzenlemesi

266 mevcut fotoğraf görsel olarak tarandı. Görünür kişi veya askı olmadığı hâlde
`model` olan 16 ve `hanger` olan 4 sunum etiketi düzeltildi. Mevcut görseller
`product_only` olarak kaydedildi. Dört ana tür hatası ürün bağlantısı ve görselle
kontrol edilerek düzeltildi. Etiketsiz kalmış dört çizim `regions.csv` içinde
`unassigned` olarak geri alındı. Kumaş görünümü ve benzer renk tonlarıyla ilgili
belirsizlikler inceleme kuyruğunda tutuldu.

Eski pilotun kullandığı birleşik tablo sürümü `data/snapshots/pilot_v1/`
altında arşivlendi. Pilot-v1 raporundaki metrikler bu eski sürüme aittir.
Yeni eğitim, fotoğraf sunumu, fotoğraf açısı ve mağazadan gelen kalıbı görsel
özellik skoru ortalamasına katmaz. Eski checkpoint kendi kayıtlı sınıf başlıkları
ile `src.training.pilot.load_model` üzerinden yüklenebilir.

Tabloları yeniden üretmek için depo kökünde
`python -m src.dataset.curate` çalıştırılır. Mevcut sürüm, onaylanmış Zara
kaynakları ve iki etiket teslimi için yapılandırılmıştır.

## Rehbere uyarlama ve yeniden üretim

`python -m src.dataset.curate` güncel insan/AI tablolarından birleşik veriyi yeniden üretir.
`python -m src.dataset.reconcile_guide --apply` yalnızca kayıtlı, fotoğraf hashleri
eşleşen 30 Kasım inceleme kararlarını uygular; sonraki ekip düzeltmeleri varsa
eski incelemeyi tekrar uygulamayı reddeder. Kararlar `data/annotations/guide_review.json`
dosyasındadır. Tarihsel teslimler ve eski pilotun sabit veri anlık görüntüsü değişmez.
Fotoğrafı bulunmayan 70 eski H&M kaydı aktif tablolardan çıkarılmıştır.
