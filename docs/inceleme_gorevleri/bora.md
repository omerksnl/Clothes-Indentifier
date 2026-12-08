# Bora'nın modeline verilecek prompt

CS423 reposunda benim adıma aşağıdaki kayıt tutarlılığı görevini tamamla.
Ömer'in yeni 600'üne yaptığın görsel inceleme zaten tamamlanmış; yeniden etiketleme
ve bütün 600'ü baştan inceleme. Yeni ürün seçme.

## Görevin: kendi düzeltme kaydını eşitlemek ve mevcut inceleme kaydını doğrulamak

1. Güncel remote'u ve yerel değişiklikleri kontrol et; başkasının çalışmasını koru.
   `docs/inceleme_gorevleri/README.md`, `data/inceleme/bora/ozet_20261207.md` ve
   `data/inceleme/emir/degisiklikler_20261207.csv` dosyalarını oku.
2. Bilinen sorun: **lcw_w6im24z8_2ffec955e5**, `color`, priority=1.
   Emir bu noktayı [46.0,34.0], RGB [27,25,39] olarak düzeltmiş.
   Ortak CSV'deki reviewer ile Bora'nın kişisel CSV'sindeki reviewer uyuşmuyor.
   Güncel kaydı ve Emir'in değişiklik kanıtını karşılaştır; ortak kökteki gerçek
   reviewer bilgisini kişisel görünüme yansıt. Renk değerini/koordinatı sırf bu metadata
   sorunu için değiştirme; yeni görsel kanıt gerekmedikçe yeniden etiketleme yapma.
3. Ömer'in 20261207 yeni 600 incelemesine ait 143 değişiklik/133 fotoğraf kaydını
   ortak ve Ömer'in kişisel güncel dosyalarıyla kayıt düzeyinde karşılaştır.
   Yeni bir teslim aynı alanı değiştirmişse eski değeri zorla geri yazma; gerekçeyi kontrol et.
   Sırf değişiklik sayısını tutturmak için yeni düzeltme üretme.
4. Ömer'in bu turdaki 597 etiketli fotoğrafının kayıtlı fingerprint'lerinin güncel
   hedef ve görüntü SHA-256 ile geçerliliğini kontrol et. Mevcut geçerli kayıtları koru.
   Uyuşmazlık varsa nedenini raporla; değişmiş görsel hedefi gerçekten tekrar incelemeden
   yeni fingerprint üretme. Bora/Emir'in incelenmemiş fotoğraflarını topluca onaylama.
5. Gerçek bir görsel hata bulursan fotoğrafı açıp rehbere göre düzelt; yalnız dosya
   uyuşmazlığını doğru etiketi bozarak giderme. İlk etiketin labeler/annotator/model
   kökenini ve geçmiş AI snapshot'larını koru. Yalnız gerçekten incelenen özelliğe reviewer yaz.
6. Gerekli CSV/Label Studio görünümü, manifest ve hash düzeltmelerini uygula.
   Görev kaydını `data/inceleme/bora/gorev_20261208.md`, yeni değişiklikleri
   `degisiklikler_20261208.csv` içinde eski/yeni değer, gerekçe ve reviewer ile tut.
   İncelemen kayıt kontrolüyse bunu açıkça yaz; yeni tam görsel inceleme yaptığını iddia etme.

Teslim: kişisel/ortak satır tutarlılığı, geçerli inceleme fingerprint'leri ve LF hash'lerini
kontrol et; initial_delivery_sha256 değişmez. Emir'in Bora incelemesine ait yeni
pushlarını koruyarak yalnız görev kapsamındaki değişiklikleri commit edip pushla.
Son mesajda commit'i, eşitlenen kayıtları ve kalan gerçek sorunları bildir.
Gereksiz script/test, eğitim veya ücretli API çalıştırma. Kısa durum bilgileri ver.
