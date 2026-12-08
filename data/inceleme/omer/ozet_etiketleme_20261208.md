# Ömer — 20261208 yeni 600 ilk AI etiketlemesi

Kapsam: `data/etiketli/omer/selection.csv[1800:2400]`. 600 fotoğrafın tamamı,
üç ayrı 200'lük AI bölümünde 30 adet 20'li görsel sayfasında görüntülendi.
64 farklı orijinal fotoğraf yakınlaştırıldı. Önerilen renk noktalarının 30 kontrol
sayfası ayrıca görüntülendi; düzeltme yapılan ilgili sayfalar tekrar kontrol edildi.
Birleştiren model ek olarak her onuncu fotoğraftan oluşan 60'lık renk örneklemini,
kaynak türünden farklı etiketlenen 10 fotoğrafı ve dışlanan fotoğrafın orijinalini kontrol etti.
Fotoğraf başına süre ölçülmedi. Bu çalışma insan doğrulaması veya bağımsız çapraz inceleme değildir.

Sonuç: **599 etiketli, 1 dışlanmış, 0 etiketleme bekleyen**.
İlk çıktı `data/etiketli/omer/ai_labels_20261208.csv` içinde korunur; çalışma
etiketleri ortak kökte ve Ömer'in kişisel görünümünde eşitlenmiştir.

| Görsel tür | Etiketli fotoğraf |
| --- | ---: |
| tshirt | 136 |
| shirt | 146 |
| trousers | 146 |
| sweater | 76 |
| sweatshirt | 95 |

Kaynakta tshirt olan 10 belirgin örgü polo üst görselden sweater olarak etiketlendi.
Pike/jersey polo üstler otomatik olarak kazak sayılmadı. Kaynak seçim kotaları
görsel etiketlere zorlanmadı. Kaynakta farklı tarif edilen düz yeşil kazak ve açık
bisiklet yaka gibi durumlarda fotoğraf esas alındı; ham mağaza verisi değiştirilmedi.

`lcw_w5l478z8_53a37ded3e` dışlandı: siyah kolsuz iç üst ile kola alınmış siyah dış
örgü giysi birlikte görünüyor; kaynağın hedef kazağı tek ve güvenilir biçimde ayrıştırılamıyor.
Bora bu dışlamayı da kendi incelemesinde gerekçesiyle değerlendirmeli.

Tür, yaka açıklığı/yapısı, kol/paça, desen/süsleme, kapüşon, kumaş görünümü,
fotoğraf açısı/sunum, pantolon boyu, pile ve kapanış görselden değerlendirildi.
Fit ve lif yüzdeleri yalnız kaynaktan korundu. En fazla üç ayrı ana renk seçildi;
gölge tonları ek renk sayılmadı. Büyük baskı/çizgi renkleri gerektiğinde korundu;
ten, bacak arası boşluk, iç katman ve küçük baskı üstündeki yanlış noktalar giderildi.
RGB değerleri bindirmesiz orijinal görüntüden örneklendi.

Bu ilk geçişte kutu/poligon çizilmedi; şablon üretilmedi. Eksik bölgeler ve belirsiz
özellikler inceleme kuyruğunda açık kalır. Kuyruk satır sayısı hatalı fotoğraf sayısı değildir.
599 görsel etiketli fotoğrafın tamamı Bora'nın sonraki AI çapraz incelemesini bekler;
reviewer alanları boş, AI kökeni ve needs_review durumu korunur.

Kontroller: 600 fotoğraf SHA-256, izinli değerler/koordinatlar, RGB örnekleri,
599 Label Studio → CSV dönüşümü, kişisel/ortak tablolar ve LF manifest hash'leri.
Eski bütün etiket satırları, 5.392 geçerli inceleme kaydı ve diğer kişilerin görev/etiket
dosyaları korundu. Görev/source bağlamı kişisel 2.400 kayıtta korunduktan sonra
tamamlanan `data/etiketlenecek/omer/` kopyası kaldırıldı.

Güncel toplam: **7.200 seçim = 5.991 etiketli + 9 dışlanmış + 1.200 bekleyen**.
Ömer: 2.393 etiketli/7 dışlanmış. Bora ve Emir'in bu turdaki 600'er görevi bekliyor.
Kapsam kaydı: `kapsam_etiketleme_20261208.csv`. Ücretli API çağrısı ve eğitim: **0**.
