# balanced600_v1 incelemesinin ikinci kontrolü — 5 Aralık 2026

Tarihsel rapor: aşağıdaki eski çıktılar kaldırıldı; `2fbb7117` Git sürümünde bulunabilir.
Güncel çalışma verisi `data/etiketli/omer/` altındadır.

İncelenen teslim: `59fc5256` commit'indeki `ai_review/` klasörü. Ham teslim ve
reviewer dosyaları değiştirilmedi. Bu kontrol; iki etiket CSV'sinin tam yapısal
karşılaştırmasını, 103 günlük kaydının uzlaştırılmasını ve değişikliklere ilişkin
17 dışlama, 9 polo, 71 kapüşon ve 4 renk örneğinin görsel taramasını kapsar.
71 kapüşon örneği temas sayfalarından tarandı; ayrıntılı kutu doğrulaması veya
600 fotoğrafın tüm özelliklerinin eksiksiz doğruluk incelemesi yapılmadı.

## Doğrulananlar

- Ham teslim korunmuş; inceleme ayrı klasörde. AI kökeni ve bütün 7.888 satırın
  `needs_review` durumu korunmuş. İki düzeltilmiş CSV'nin ortak alanları aynı.
- Orijinal 7.973 satır / 449 fotoğraf, çalışma kopyasında 7.888 satır / 444 fotoğraf
  olmuş. Dışlanan 17 fotoğrafın 5'i bu CSV'de bulunuyordu; etiketleri kaldırılmış.
  Kalan 12 zaten dönüştürülemeyen ham yanıtlar arasındaydı.
- Dışlamalar dışında gerçek farklar: 71 hood ve 8 garment_type alanı. Bu farkların
  tamamının günlük kaydı var. Gizli veya günlüksüz bir alan değişikliği bulunmadı.
- Üst giyimde hood=not_applicable sorunu ve polo yakasının tek başına shirt
  anlamına gelmediği kuralı geçerli. İncelenen polo fotoğrafları bu kaygıyı
  destekliyor; polo sınıflandırmalarının tamamına ilişkin genel doğruluk iddiası
  çıkarılamaz. Özellikle triko polo sınırında ürün bilgisi de değerlendirilmelidir.

## Sorunlar ve bekleyen işler

1. **17 dışlamanın 16'sı fazla geniş.** Rehber açıkça bir alanın görünmemesinin
   diğer alanları geçersiz kılmadığını söylüyor. Örneğin
   `lcw_w6kd51z8_283b9d242b` yaka ve kareli deseni,
   `lcw_w6kq26z8_70ff73e991` kot yüzeyi ve düğmeli bel kapamasını gösteriyor.
   Doku yakın çekimleri de doku/desen için yararlı. Bunlar bütün fotoğrafın
   dışlanması yerine alan bazında işlenmeli. `lcw_w6fk59z8_073b68360b` ise birden
   çok katlı kıyafet içeriyor; tek hedef seçimi güvenilir değil. Yeni çalışmada
   yalnız bu fotoğraf dışlanıyor; 599 istek kalıyor. Bu 599'un doğru veya eğitime
   hazır olduğunu söylemez. Reviewer'ın orijinal dışlama listesi korunuyor.
2. **Dokuz polo düzeltmesinin yalnız sekizi çıktıya uygulanmış.**
   `lcw_w6ae19z8_140c273e46` hem orijinal hem reviewed CSV'de yok. Ham yanıtı
   reddedilen bu örneğe ilişkin tür düzeltmesi öneri düzeyinde kalmış; çıktıdaki
   uygulanmış düzeltme sayısına eklenmemeli. Kayıt kurtarma hâlâ bekliyor.
3. **Dört renk kaydında günlük ile çıktı farklı anlam taşıyor.** Günlükte action
   uncertain ama new_value=unknown; CSV'de eski RGB ve koordinatlar korunmuş.
   Bu, yapılmış düzeltme değildir. `lcw_w6di00z8_a8a888c019` iç beyaz katman,
   `lcw_w6lj16z8_0485637776` bacak arası boşluk ve
   `lcw_s6gd76z8_40abc44a30` alın üzerindeki noktalar çözülmeyi bekliyor.
   `mango_37027774_19ce46938f` gerçekten beyaz desenli bir gömlek gösteriyor;
   beyaza yakın RGB tek başına yanlışlık kanıtı değil. Kesin hata ile uyarı
   ayrı raporlanmalı; önerilen değer uygulanmış gibi günlüklenmemeli.
4. **Kapüşon gerekçesi topluca kopyalanmış.** 71 kayıtta 67 front, 3 back, 1 side
   var. Dört unknown değerin gerekçesinde bile front/not_visible deniyor.
   not_applicable'ın kaldırılması doğru; yeni değerin doğruluğu her fotoğrafın
   görünürlüğüne bağlı. Özellikle arka görünümde yokluğu açıkça görünen kapüşon
   için absent ayrıca değerlendirilmeli. Bu 71 kayıt insan onayı almış sayılmaz.
5. **Sayım ve neden iddiaları daraltılmalı.** failures.csv içinde 143 global/bölge
   çatışması, 4 üst giyim bel kapsamı, 3 geçersiz/belirsiz bölge ve 1 bel çoklu
   değer hatası var. Ham yanıtlarda global pattern=unknown iken pattern bölgesi
   bulunan 143 fotoğraf var. Rapordaki 142/%94,0 ve bir başka yerdeki bütün 151'in
   tek desen çelişkisinden reddedildiği ifadeleri aynı kapsama sahip değil.
   Metadata kuralının modele pattern=unknown dedirttiği olası açıklamadır;
   nedensellik karşılaştırmalı deneyle doğrulanmış değil.
6. **Maliyet önerileri ölçüm değil.** Kaydedilmiş toplam 3,83960895 USD ve reasoning
   ağırlığı geçmiş koşuya ait ölçümlerdir. Dört kat tasarruf, başka sağlayıcıların
   kalitesi/fiyatı ve GPU süresi tahmindir; doğrulanmış sonuç diye kullanılmamalı.

## Uygulanan süreç düzeltmesi

Yeni [review prompt'u](../annotation_review_prompt.md) gerçek CSV farkı ile
öneriyi, fotoğraf ile alan dışlamasını, görsel kanıt ile varsayımı ayırıyor.
İnceleme çıktısı, asıl veri gibi ayrıca kontrol edilecek. Bu kontrol yapılmadan
reviewer önerileri aktif etiketlere veya pipeline'a otomatik aktarılmayacak.

Önceki v2'de 17 dışlamayı doğrudan uygulamam fazla genişti. Worker ve notebook
şimdi ikinci kontrolden geçen tek dışlamayı kullanıyor; yakın çekim kuralı da
alan bazlı korumaya göre düzeltildi. Yeni run adı `v2_audited`; önceki plan veya
ham dosyalar üzerine yazılmıyor. Ücretli iş ve eğitim başlatılmadı. Reviewed
etiketlerdeki bekleyen hata ve eksikler bu işlemle düzeltilmiş sayılmıyor.

## Sonraki uygulama — ana 600'lük set düzeltildi

Kullanıcının düzeltme talebi üzerine 600 fotoğraf desen ve renk noktaları için
tarandı; bildirilen bölge hataları ayrıntılı görüntülerden düzeltildi. Güncel
çıktı o tarihte `data/arsiv/omer_ilk_duzeltme/` altına kaydedildi. Önceki bölümdeki
bekleyen işler açıklaması bu uygulamadan önceki durumu anlatır.

599 fotoğrafın 10.592 etiket satırı oluşturuldu; tek belirsiz kıyafet yığını
dışlandı. Önceden dönüşümden düşen 151 yanıtın tamamı geri alındı. 9 polo
düzeltmesi artık çıktıda mevcut. 868 etiket/bölge/renk/dışlama değişikliği gerçek
eski-yeni değerleriyle günlükte. Desen alanları, kapüşon kapsamı/görünürlüğü,
renk örnekleri, yakın çekim görünürlüğü ve bildirilen yanlış kutular düzeltildi.

`output/balanced_600_v1/tasks.json` ve dağıtım ZIP'i de güncellendi; dosyalar
yalnız ayrı bir analiz klasöründe bırakılmadı. CSV ile Label Studio tahminlerinin
yeniden dönüştürülmüş satırları birebir aynı; 599 yanıtın şema ve koordinat
kontrolü geçti. Ham teslimdeki bütün dosyaların hash'leri değişmeden korundu.
379 kalan inceleme kaydı ağırlıkla eksik bölge çizimleri ve sınıf/kaynak
belirsizliğidir. Tamamının insan onaylı veya bütün kutularının görsel olarak
doğru olduğu iddia edilmez; needs_review korunur.
