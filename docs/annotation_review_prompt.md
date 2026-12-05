# Etiket inceleme prompt'u

Bu repodaki etiketleme teslimini incele. Amaç bütün kayıtları zorla tamamlamak
değil, kanıtlanmış yanlışlıkları düzeltmek ve bir sonraki tur için somut geri
bildirim üretmek. `docs/etiketleme_rehberi.png` ve `docs/data_labeling.md`
kurallarını birlikte oku. Birbirleriyle çelişen kurallarda karar uydurma; çelişkiyi
örnekle bildir. Önceki reviewer'ın önerileri de doğrulanması gereken bulgulardır.

600'lük turda başlangıç kopyan `data/annotations/current/balanced600_v2/` olsun.
Ham eski teslimi karşılaştırma için kullan; sonraki incelemede uygulanmış
düzeltmeleri eski tahminlerle sıfırlama. Tesliminde kesin hataların gerçekten
düzeltildiği dosyalar bulunsun; yalnız bulgu raporu hazırlamak yeterli değil.

Güncel V2 doğrudan görsel ilk geçiştir. Eski API batch'i
`submissions/openai/balanced600_batch_v2/` altında arşivdir. Güncel sette
`proposed_regions_not_applied.json` içindeki kutular yalnız öneridir; uygulanmış
etiket sayılmaz. Fotoğraftan doğrulamadan bunları etiket dosyasına geçirme.

1. Ham yanıtları, yerel kontrolden geçen ve reddedilen kayıtları ayrı incele.
   Dönüşümden geçmek görsel doğruluk değildir; reddedilmek bütün alanların yanlış
   olduğu anlamına gelmez. İstatistiksel tarama, hedefli görsel kontrol ve eksiksiz
   görsel incelemenin kapsamlarını açıkça ayır. Hangi fotoğraf/özelliğe gerçekten
   baktığını kaydet; örneklemden bütün veri için doğruluk oranı çıkarma.
2. Değiştirdiğin görsel etiketi o fotoğraf üzerinde doğrula. Türü yalnız polo yaka,
   ürün adı veya kaynak sınıfına bakarak değiştirme; fotoğrafı ve ürün bilgisini
   birlikte değerlendir. Yaka açıklığı ve yaka yapısını; desen ve süslemeyi ayır.
   Kol kutusu uzun referans kutusudur. Renk noktası hedef dış giysinin üzerinde
   olmalı; teni, iç kıyafeti ve arka planı örnekleme. Beyaz RGB tek başına hata
   değildir: beyaz kumaş da beyazdır. Emin değilsen uncertain olarak bırak.
3. Yakın çekim veya kesik kol/paça nedeniyle bütün fotoğrafı dışlama. Görünen yaka,
   doku, desen, renk ve bel gibi özellikler kullanılabilir; görünmeyenleri
   not_visible yap. Tüm fotoğrafı ancak yanlış/bozuk görsel veya tek hedefin
   seçilemediği yığın gibi somut bir gerekçeyle dışla. Tek alan hatası diğer
   alanları geçersiz kılmaz. Önerilen dışlamaları ayrı listele; otomatik olarak
   eğitim verisine veya sonraki API seçim listesine uygulama.
4. unknown, not_visible ve not_applicable farklıdır. Üst giyimde hood uygulanır;
   görünmüyorsa not_visible olabilir. Ön/arka/yan görünümü fotoğraftan doğrula;
   bütün üst giyimlere aynı görünüm gerekçesini kopyalama. Görsel kanıt olmadan
   toplu etiket değiştirme. Yapısal kural kontrolünü görsel inceleme diye sunma.
5. Orijinal teslimi değiştirme. Ayrı bir reviewer klasöründe aynı şemaya sahip
   düzeltilmiş kopyaları ve review_changes.csv dosyasını üret. Günlük alanları:
   photo_id,product_id,feature,old_value,new_value,action,reason,evidence,reviewer.
   corrected gerçek dosya farkını, uncertain çözülmemiş öneriyi ifade eder.
   uncertain satırında uygulanmamış yeni değeri olmuş gibi yazma; mevcut değeri
   koru ve öneriyi evidence içinde belirt. Eski/yeni değerlerde gerçek etiket ve
   koordinatları yaz; annotated gibi yer tutucu kullanma. Kutu/nokta değişikliği
   de günlükte olmalı. Genel etiket, bölgeler ve farklı CSV kopyaları tutarlı olsun.
6. Yerel kontrolden reddedilmiş bir ham yanıtı düzelttiysen, kayıt gerçekten
   düzeltilmiş çıktıda yer alsın; aksi halde yalnız öneri/tespit diye raporla.
   Gerçekten değişen fotoğraf, alan ve satır sayılarını ayrı ver. Dışlanan
   fotoğrafların etiket dosyalarında kalmadığını ve bütün gerçek farkların günlükte
   bulunduğunu kontrol et. AI kökeni ve needs_review durumunu koru; AI incelemesini
   insan onayı veya eğitim için hazır altın veri olarak işaretleme.
7. review_findings.md içinde label_error, region_error, source_data_error,
   unusable_image, validator_error ve needs_human_decision ayrımı yap. Her bulguya
   fotoğraf kimliği, kanıt, kapsam ve uygulandı/bekliyor durumunu ekle. Pipeline
   davranışının nedeni kanıtlanmadıysa hipotez olduğunu söyle. Bir hatanın bütün
   reddetmelerin nedeni olduğunu sayısal kontrol olmadan ileri sürme.
8. pipeline_feedback.md içinde model prompt'u, şema, veri seçimi, doğrulayıcı ve
   bu inceleme prompt'u için ayrı somut öneriler yaz. Ölçülmüş maliyet ile tasarruf
   tahminini ayır; ücretsiz deney veya kesin hız/kalite/tasarruf vaat etme.

Pipeline/notebook kodunu değiştirme, ücretli API veya eğitim işi başlatma, aktif
etiketlere otomatik birleştirme yapma. Teslimindeki farklar ve kanıtlar ayrıca
kontrol edildikten sonra pipeline güncellenecek.
