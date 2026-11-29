# Pilot v1 eğitim analizi

Bu rapor 26 Kasım pilotuna ait. Kullanılan veri sürümü
`data/snapshots/pilot_v1/` altında arşivlendi. 29 Kasım tablo düzenlemesinin
etiket kapsamı ve eğitim başlıkları [veri rehberinde](../docs/data_labeling.md)
açıklanıyor.

Bu çalışma, EfficientNetV2-S ile kıyafet özelliklerinin öğrenilebildiğini sınayan
küçük bir pilot. Çıkan yüzdeler genel kullanım başarısını göstermek için yetersiz.
Test, aynı markanın benzer ürün fotoğraflarından oluşuyor. Bazı özelliklerde tek
sınıf bulunuyor, diğerlerinde ise yalnızca birkaç onaylı örnek ölçülebiliyor.
Özellikle üst–alt giyim ayrımının kolaylığı, kıyafet türü skorunun yorumunu etkiliyor.

## Testin gerçekte ölçtüğü kapsam

Test klasöründe 17 insan etiketli ürün var. Kıyafet türü onaylı olan 13 ürünün
dağılımı 4 tişört, 3 sweatshirt, 4 pantolon ve 2 eşofman altı. Bunlar 7 üst ve
6 alt giyim örneği oluşturuyor. Gömlek ve kazak için onaylı test örneği yok.
Modelin altı kıyafet türünün tamamında başarılı olduğu sonucuna varılamaz.

Üst–alt ayrımı 13/13 doğru. Üst giyim içindeki tür tahmini 7/7, alt giyim içindeki
tür tahmini 5/6 doğru. Tek tür hatası bir eşofman altının pantolon olarak
etiketlenmesi. Test, üst–alt ayrımının ötesinde az sayıda alt tür örneği içeriyor.
Bu sayı, yeni kesimlere, markalara ve gerçek kullanıcı fotoğraflarına genellemeyi
ölçmek için çok küçük.

Yalnızca üst–alt grubunu bildiği varsayılan ve her grupta eğitimde en sık görülen
türü söyleyen bir referans, üstlerde sweatshirt, altlarda pantolon seçerek 7/13
doğruya ulaşır. Modelin 12/13 sonucu bu referansı geçiyor. Bununla birlikte,
13 örnekteki bir hata başarıyı yaklaşık 7,7 yüzde puan değiştiriyor.

## Eğitim ve model kaydı

| Alan | Değer |
| --- | --- |
| Model | ImageNet başlangıç ağırlıklarıyla EfficientNetV2-S |
| Eğitilmiş parametre sayısı | 20.288.935 |
| Girdi | En-boy oranı korunarak doldurulmuş 384×384 RGB |
| Eğitim | 232 ürün, 73 insan ve 159 AI etiketi |
| Doğrulama | 17 insan etiketli ürün |
| Test | 17 insan etiketli ürün |
| AI eğitim ağırlığı | 0,35 |
| İnsan needs_review eğitim ağırlığı | 0,5 |
| Değerlendirme etiketleri | Yalnızca insan verified satırları |
| Batch boyutu | 16 |
| İlk aşama | 3 epoch sabit backbone ile başlık eğitimi |
| Fine-tuning öğrenme hızları | Backbone 0,00002, başlıklar 0,0003 |
| Planlanan / tamamlanan epoch | 20 / 16 |
| En iyi checkpoint | 11. epoch |
| Çalıştırılan GPU | Tesla T4 |
| PyTorch / Torchvision | 2.14.1+cu130 / 0.29.1+cu130 |

En iyi model [best.pt](../models/efficientnetv2s_pilot_v1/best.pt) dosyasında,
tam ayarlar ve sınıf sıraları [run.json](../models/efficientnetv2s_pilot_v1/run.json)
dosyasında. Checkpoint yaklaşık 78,24 MiB. Fotoğraf düzeyinde özellik, çoklu
baskı/süsleme etiketi ve sıralı RGB tahmini yapıyor. Bölge kutuları eğitimde
lokalizasyon hedefi olarak kullanılmamış.

## Öğrenme seyri

Eğitim loss değeri 0,6382'den 0,2336'ya düştü. En iyi doğrulama skoru
11. epoch'ta 0,7793 oldu. Sonraki beş epoch bu değeri geçemediği için erken
durdurma çalıştı ve 11. epoch'un ağırlıkları seçildi.

Doğrulamadaki özellikler arası ortalama macro F1 0,7793, testteki karşılığı
0,6019. Aradaki yaklaşık 17,74 yüzde puan fark, küçük doğrulama kümesine göre
model seçimi ve sınıf dağılımındaki farklarla birlikte yorumlanmalı. Örneğin
doğrulamada yaka açıklığı için yalnızca bisiklet yaka bulunurken testte dört
farklı değer var. Eğitim loss'unun iyileşmesi tüm özelliklerde genellemenin
iyileştiği anlamına gelmiyor.

![Eğitim eğrileri](pilot_v1/learning_curves.png)

## Özellik bazında test sonuçları

Referans sütunu, eğitim kümesinde ağırlıklı olarak en sık görülen sınıfı her
fotoğrafa söyleyen sabit tahminin accuracy değeridir. Referans sınıf seçimi test
etiketlerine bakılarak yapılmadı. F1, testte gözlenen sınıflar üzerinde macro
ortalama. Örnek sayısı her özelliğin onaylı ve uygulanabilir hedef sayısıdır.

| Özellik | Örnek | Model accuracy | Model macro F1 | Sabit referans accuracy |
| --- | ---: | ---: | ---: | ---: |
| Kıyafet türü | 13 | %92,31 | 0,889 | %30,77 |
| Yaka açıklığı | 4 | %25,00 | 0,125 | %25,00 |
| Yaka tipi | 5 | %40,00 | 0,222 | %40,00 |
| Kol boyu | 7 | %85,71 | 0,462 | %85,71 |
| Desen | 5 | %100,00 | 1,000 | %100,00 |
| Kapüşon | 7 | %100,00 | 1,000 | %85,71 |
| Kalıp | 13 | %30,77 | 0,200 | %38,46 |
| Kumaş görünümü | 7 | %57,14 | 0,452 | %0,00 |
| Paça tipi | 6 | %16,67 | 0,100 | %33,33 |
| Fotoğraf açısı | 12 | %100,00 | 1,000 | %100,00 |
| Sunum biçimi | 10 | %100,00 | 1,000 | %100,00 |
| Pantolon boyu | 5 | %100,00 | 1,000 | %100,00 |
| Ön pile | 5 | %60,00 | 0,375 | %60,00 |

Desen testindeki beş örneğin tamamı düz. Fotoğraf açısında yalnızca ön görünüm,
sunumda yalnızca serili ürün, pantolon boyunda yalnızca tam boy ölçülmüş. Bu dört
başlıktaki %100 sonuç, ilgili özelliklerin bütün sınıflarının öğrenildiğine kanıt
oluşturmuyor. Kol boyunda da sürekli uzun kol demek modelle aynı skoru getiriyor.

13 başlığın ortalaması olan 0,6019 değerini genel doğruluk olarak sunmamak
gerekir. Tek sınıflı bu dört başlık çıkarıldığında kalan dokuz başlığın ortalama
macro F1 değeri yaklaşık 0,425. Bu ek hesap, kolay başlıkların ortalamaya etkisini
göstermek için kullanıldı. Karşılaştırmalarda özellik bazındaki örnek ve sınıf
sayıları birlikte verilmelidir.

Kalıp ve paça accuracy değerleri sabit referansın altında. Yaka açıklığı ve yaka
tipinde accuracy referansla aynı. Kumaş görünümünde referansa göre gelişme var,
ancak yalnızca yedi test örneği bulunduğundan kararlı bir sonuç olarak
değerlendirilemez. Kapüşonda pozitif sınıf desteği de çok küçük.

![Özellik ve sabit referans karşılaştırması](pilot_v1/feature_accuracy.png)

## Baskı/süsleme ve renk

Baskı/süsleme micro F1 değeri 0,8462. Onaylı 13 test örneğinin 11'i süslemesiz,
2'si yazılı. Her ürüne süsleme yok demek de aynı micro F1 değerini veriyor.
Bu nedenle bu başlıkta öğrenilmiş ayırt edicilik gösterilmiş sayılmaz. Çiçek,
geometrik şekil ve logo ayrımı için onaylı test örnekleri gerekli.

Renk varlığı micro F1 değeri 0,8000. RGB hatası 15 renk örneğinde kanal başına
ortalama 53,04 seviye; kanal aralığı 0–255. Eğitimdeki renklerin ağırlıklı
ortalamasını her fotoğrafa veren referansın hatası 74,02. Model yaklaşık %28,3
daha düşük hata üretse de RGB hassasiyeti hâlâ düşük. Bu ölçüm, işaretlenen
nokta/bölge örneklerinin RGB değerlerine dayanıyor. Kıyafetin tam yüzeyindeki
renk alanını ölçen bir segmentasyon değerlendirmesi yapılmadı.

## Verinin ve ölçümün sınırları

- Kıyafet sınıfları ve ince özellikler dengesiz. Özellik başına yalnızca 4–13
  onaylı test hedefi var. Bazı sınıfların hiç test örneği yok.
- Değerlendirme tek markanın ticari fotoğrafları üzerinde. Gündelik ortam,
  telefon fotoğrafı, askı ve model üzerinde giyim başarısı bu sonuçlardan
  çıkarılamaz.
- İnsan etiketlerinin bir bölümü needs_review olduğu için değerlendirmeden
  maskelenmiş. Testte 17 fotoğraf bulunsa da her başlık 17 fotoğrafta ölçülmüyor.
- Eğitimdeki 159 AI etiketinin doğruluğu bağımsız olarak ölçülmedi. AI katkısının
  faydası, aynı bölünmede insan verisiyle eğitilen karşılaştırma olmadan bilinmez.
- Kalıp etiketleri çoğunlukla mağazadan geliyor. Fotoğraftaki bolluk ile mağaza
  terimleri birebir örtüşmeyebilir. Kumaş görünümü notlarında da pamuk içeriği
  ile yüzey dokusunun karıştırıldığı örnekler var.
- Model bütün fotoğrafı kullanıyor. Yaka, kumaş dokusu ve paça gibi yerel
  ayrıntılar için mevcut kutuların crop/ROI denemesinde değerlendirilmesi anlamlı.
- Softmax skorları kalibre edilmiş güven olasılığı olarak değerlendirilmemeli.

## Sonraki deney için öncelikler

1. Aynı üst–alt grup içinde birden fazla tür ve kesimi kapsayan dengeli insan
   test verisi eklemek. Gömlek ve kazak için ayrı onaylı test örnekleri toplamak.
2. Uzun/kısa/sıfır kol, çeşitli yaka biçimleri ve paça türlerini testte yeterli
   sayıda temsil etmek. Tek sınıflı başlıkları ana başarı özeti olarak sunmamak.
3. Pamuk içeriği, düz yüzey, tüylü yüzey ve havlu doku etiketlerini gözden
   geçirmek. Kaynak kalıp bilgisini görsel etiketlerden açıkça ayırmak.
4. Aynı bölünmede insan-only ve insan+AI eğitimi karşılaştırmak. Yerel özellikler
   için ROI crop, renk için kıyafet maskesi üzerinden çıkarım denemek.
5. İleride yeni test verisi ayırıp son model kararlarından sonra bir kez ölçmek.
   Mevcut test artık model geliştirme kararları için incelendiğinden sonuçlar
   keşifsel pilot sonuçları olarak kaydedilmeli.

## Doğrulama ve dosyalar

Gönderilen notebook'ta hata çıktısı yok ve kod hücreleri depodaki eğitim
notebook'uyla aynı. Checkpoint güvenli weights-only yükleme ile açıldı ve bütün
parametreler model mimarisine eksiksiz yüklendi. Aynı 17 test fotoğrafında CPU
üzerinde yeniden hesaplanan macro F1 tam olarak 0,601925425002348 çıktı.
RGB MAE, GPU sonucundan yaklaşık 0,000003 seviye farklı.

Modelin kayıtlı veri hash'i LF satır sonlarıyla yerel birleşik veriden yeniden
üretilebildi. Windows CRLF farkı ham dosya hash'ini değiştiriyor. Ürün bölünmeleri
ve sınıf sıraları da kayıtlı ayarlarla eşleşti.

Kaynak metrikler, sınıf kapsamı, bölünme listesi, yeniden hesaplanan metrikler,
sabit referanslar ve test tahminleri [pilot_v1](pilot_v1/) klasöründe.
En iyi checkpoint'in SHA-256 özeti ayrıca [artifact_manifest.json](pilot_v1/artifact_manifest.json)
dosyasında kayıtlı.
