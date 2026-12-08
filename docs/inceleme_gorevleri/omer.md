# Ömer'in modeline verilecek prompt

CS423 reposunda benim adıma aşağıdaki incelemeyi yap ve gerçek hataları düzelt.
Bu görev henüz tamamlanmadı. Yeni ürün seçme veya ilk etiketlemeyi baştan üretme.

## Görevin: Emir'in yeni 600'ünü incelemek

1. Güncel remote'u kontrol et, yerel kullanıcı değişikliklerini koru. Önce
   `docs/inceleme_gorevleri/README.md`, `docs/data_labeling.md`,
   `docs/etiketleme_rehberi.png` ve `data/inceleme/emir/ozet_20261207.md` dosyalarını oku.
2. Kapsam `data/etiketli/emir/selection.csv` dosyasının **1200:1800** aralığındaki
   600 photo_id'dir (sıfırdan başlayan Python dilimi). Eski 1.200 kapsam dışıdır.
3. Bu 600 fotoğrafın tamamını görüntüleyerek mevcut görsel özellikleri kontrol et.
   Doğru etiketleri koru. Küçük/belirsiz ayrıntıyı orijinal fotoğraftan yakınlaştır.
   Yalnız kaynak sınıfı/kuyruk taraması yaparak incelemeyi tamamlandı sayma.
4. Özellikle renk noktası ve RGB'nin hedef kumaşa düşmesini, kapüşon görünürlüğünü,
   gerçek türü, yaka/kol/paça, desen/süsleme, kumaş görünümü ve bölge tutarlılığını denetle.
   Şablon kutu üretme. Fit ve lif yüzdelerini fotoğraftan tahmin etme.
   Belirsizi uygun unknown/not_visible/not_applicable değeri ve gerekçeyle bırak.
   Tek hedef seçilemiyorsa gerekçeli dışla; sayıyı korumak için veri uydurma.
5. Görsel hataları ortak `data/etiketli/labels.csv` ve Emir'in güncel kişisel görünümünde
   düzelt; indeks/Label Studio/inceleme kuyruğu/kaynak önerileri/manifestleri eşitle.
   Ham mağaza tablolarını ve ilk AI teslim snapshot'larını değiştirme.
6. Emir'in yeni 10.920 satırındaki eksik köken bilgisi **Emir'in görevidir**.
   Kendi inceleme modelini ilk etiketleyen model gibi yazma. Emir'in metadata pushunu
   birleştir ve koru; bu bağımlılık yüzünden görsel incelemeyi bırakma.
7. Değişiklikleri `data/inceleme/omer/degisiklikler_20261208.csv` içinde
   `photo_id,feature,old_value,new_value,reason,reviewer` alanlarıyla kaydet.
   İncelenen fotoğraf ve özellik kapsamını `gorev_20261208.md` içinde açıkla;
   değişmeyen ama kontrol edilen fotoğraflar da kapsamda yer alsın.
8. Yalnız tüm görsel hedef kontrolü biten fotoğrafların `review_status.json`
   fingerprint'ini mevcut `load_records`/`digest` biçimiyle güncelle. Önceki 4.192
   geçerli incelemeyi koru; Bora'nın henüz incelenmeyen fotoğraflarını onaylama.
   AI incelemesini insan doğrulaması diye yazma.

Teslim: temel CSV/JSON, izinli değer, koordinat, renk noktası, kişisel/ortak görünüm,
durum sayısı ve LF hash kontrollerini yap. Uygulanan düzeltmeler sonrası manifestleri
güncelle; initial_delivery_sha256 değişmez. Remote değişikliklerini kayıpsız birleştir,
yalnız bu görev değişikliklerini commit edip pushla. Son mesajda commit'i, gerçekten
incelenen kapsamı, değişiklik/dışlama sayısını ve kalan işleri yaz.

Fotoğrafa yaklaşık 30 saniye, zor örneğe en fazla 20 ek saniye hedefle; ölçülmeyen
süre uydurma. Gereksiz script/test, eğitim veya ücretli API çalıştırma. Kısa durum bilgileri ver.
