# Emir'in modeline verilecek prompt

CS423 reposunda benim adıma iki açık işi tamamla. Yeni ürün seçme veya kendi 600'ümü
baştan etiketleme. Yalnız rapor bırakma; gerçek düzeltmeleri dosyalara uygula.

## 1. Kendi yeni 600'ümün eksik köken bilgisini düzelt

Önce güncel remote/yerel değişiklikleri, `docs/inceleme_gorevleri/README.md` ve
`data/inceleme/emir/ozet_20261207.md` dosyalarını kontrol et.
Kapsam `data/etiketli/emir/selection.csv[1200:1800]` içindeki 600 photo_id'dir.
Yeni 10.920 satırda labeler/annotator/model boş; kişisel görünümde source/product_id
alanları da eksik. Bunları selection, kaynak görevleri, kendi ilk teslimin ve özetindeki
kanıttan tamamla. Kanıtlanan ilk model `gemini-4-neon-direct-visual`, annotator `ai`,
labeler `emir` olmalıdır; çelişki varsa uydurmadan raporla.

Ortak ve Emir'in güncel kişisel CSV/Label Studio görünümünü eşitle. Görsel etiket veya
koordinatı sırf köken alanı eksik diye değiştirme. İlk AI snapshot'ını değiştirme;
metadata onarımını ayrı değişiklik kaydında açıkla. Metadata eksikliğinin giderilmesi
görsel inceleme sayılmaz; kendi yeni 600'ümü reviewed yapma. Bu kısmı önce pushla ki
Ömer'in Emir görsel incelemesiyle birleştirmek kolay olsun.

## 2. Bora'nın yeni 600'ünün görsel incelemesini tamamla

Kapsam `data/etiketli/bora/selection.csv[1200:1800]` içindeki 600 photo_id'dir.
Önceki raporunda 600 kayıt taranmış ama yalnız 6 fotoğraf gerçekten açılmış.
Bu, bütün teslimin görsel incelemesi değildir. Eksik görsel kontrolü tamamla.
Önceki 6 fotoğrafın gerçekten kontrol edilen özelliklerini yeniden yapman gerekmez;
orada incelenmemiş özellikler varsa onları da tamamla. Kayıtları taramakla yetinme.

Fotoğrafları gerçekten görüntüle, küçük/belirsiz ayrıntıyı orijinalden yakınlaştır.
`docs/data_labeling.md`, `docs/etiketleme_rehberi.png` ve schema'daki izinli değerleri kullan.
Tür, yaka/kol/paça, kapüşon, kapanış, pile, desen/süsleme, kumaş görünümü,
renk noktaları/RGB ve bölge tutarlılığını değerlendir. Fit/lif yüzdeleri kaynaktan gelir.
Ten/arka plan/iç katmandan renk alma; ince çizgiye düşen noktayı baskın renk sanma.
Görmeden şablon kutu üretme. Belirsizi uygun değer ve gerekçeyle bırak; hedef belirsizse dışla.
Doğru etiketleri koru; kaynak sınıfına veya 120'şer kotaya uydurma.

Gerçek hataları ortak kökte ve Bora'nın güncel kişisel görünümünde düzelt; indeks,
Label Studio, inceleme kuyruğu, kaynak önerileri ve manifestleri eşitle. Ham kaynakları
otomatik değiştirme. İlk kökeni kendine çevirme; yalnız incelenen özelliğe reviewer yaz.
Bora'nın kendi reviewer düzeltmesi için yaptığı yeni pushu koru.

Değişiklikleri `data/inceleme/emir/degisiklikler_20261208.csv` içinde
photo_id,feature,old_value,new_value,reason,reviewer ile kaydet. Fotoğraf/özellik bazında
gerçek inceleme kapsamını `gorev_20261208.md` içinde tut; değişmeden kontrol edilenleri de belirt.
Yalnız tüm görsel hedef kontrolü tamamlanan Bora fotoğraflarının fingerprint'ini mevcut
load_records/digest biçimiyle güncelle. Mevcut geçerli 4.192 incelemeyi ve Ömer'in yeni
inceleme kayıtlarını koru. Genel dosya hash'iyle bütün teslimleri onaylama.
AI incelemesini insan doğrulaması sayma.

Teslim: veri hesabı, izinli değer, koordinat, renk noktası, kişisel/ortak eşitliği ve LF
hash kontrollerini yap. initial_delivery_sha256 değişmez. Başkasının güncellemelerini
kayıpsız birleştir; görev değişikliklerini commit edip pushla. Son mesajda iki görevin
durumunu ayrı ver: metadata onarılan satır sayısı; gerçekten görsel incelenen fotoğraf
sayısı, düzeltmeler/dışlamalar ve kalan işler. İnceleme bitmediyse açıkça kısmi de.

Fotoğrafa yaklaşık 30 saniye, zor örneğe en fazla 20 ek saniye hedefle; ölçülmeyen süre
uydurma. Gereksiz script/test, eğitim veya ücretli API çalıştırma. Kısa durum bilgileri ver.
