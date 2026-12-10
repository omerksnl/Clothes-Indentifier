# 8K kıyafet kırpma pipeline'ı

Amaç: aynı 8.383 eğitim ve sabit 300/300 değerlendirme kimliğiyle, tam görüntü
ResNet-50 karşısında otomatik kıyafet kırpımının etkisini ölçmek.

İki aşama vardır; ilk aşama iki hazır ağı birleştirir:

1. Tamamlanmış 8K fine-tune modelinin tür olasılıkları + dondurulmuş
   [Grounding DINO tiny](https://huggingface.co/IDEA-Research/grounding-dino-tiny/tree/a2bb814dd30d776dcf7e30523b00659f4f141c71)
   kıyafet kutuları. Gerçek tür, sunum, etiket koordinatı, ürün adı ve URL yönlendirmeye verilmez.
2. Kırpım üzerinde sıfırdan ImageNet başlangıcıyla eğitilen ayrı ResNet-50 özellik
   modeli. Eski 8K ağırlıkları bu ikinci modele başlangıç olarak yüklenmez.

Bu, iki aşamalı ve toplam üç ağ kullanan ilk prototiptir; iki yeni ağ eğitilmez.
Tür yönlendiricisi eski 8K ağırlığını kullanır; dedektör önceden eğitilmiştir;
yalnız ikinci aşama yeniden eğitilir. Ücretli API ve HF token gerekli değildir.

Kutu adayları dedektör güveni ile tahmin edilen tür olasılığına göre seçilir.
Çok küçük/geçersiz kutular atılır; benzer puanlı farklı konumlar, düşük tür güveni
ve bulunamayan kutu tam görüntüye döner. Kenar payı yaka/kol/paçanın kesilmesini
azaltır. Bu, ilk aşama hatasını ortadan kaldırmaz; yanlış hedef seçimi olasılığı
çıktıda görünür kalır. Her test fotoğrafı skorlanır; yalnız başarılı kırpımların
skoru ana sonuç olarak sunulmaz.

Kutular, olasılıklar ve çalışma imzaları Drive'da yeniden kullanılabilir kayda
yazılır. Kırpılmış PNG'ler Colab yerel diskinde oluşturulur; kopma sonrası aynı
kutulardan yeniden üretilebilir. Dedektör hazırlığı kesilince tamamlanan kayıtlar
korunur. Kod/veri/kaynak checkpoint/dedektör/ayar değişikliği eski cache'i ezmez.

İlk karşılaştırmada epoch=25, patience=5, seed=423, head LR=1e-3, encoder LR=1e-5,
weight decay=1e-4 ve etkin batch=32 korunur. Tamamlanmış eski model ve split salt
okunur. Sabit test için `RUN_TEST` ayrıca açılır; ayar seçimi doğrulamadan yapılır.
GPT tekrar çağrılmaz. Pipeline için toplam hazırlık süresi ve düşülen tam görüntü
oranı, özellik/renk hataları ve model/flat-lay/ürün alt grupları raporlanır.
Ön hazırlık (model yükleme dahil), yerel PNG üretimi ve ikinci aşama eğitim süreleri
ayrı tutulur. Kesilen hazırlığın son checkpoint'teki süresi alt sınırdır; tam
uçtan uca tek-fotoğraf gecikmesi ölçülmüş gibi sunulmaz. Aynı çıktı klasörü tek
Colab oturumu tarafından yazılır.

Tür yönlendiricisi eğitim fotoğraflarını önceden gördüğü için eğitimdeki kutu seçimi
doğrulamadan daha kolay olabilir. Bu ilk prototipin sınırıdır; eğitimdeki tür
doğruluğu genelleme başarısı olarak sunulmaz. İlk aşamanın hataları final test
sonucunda korunur; gerçek türle hedef kutu seçimi yapılmaz.

## Uygulama planı

Notebook artık `pipeline_resume` katmanını kullanır; PNG dosyasının baytları yerine
doğrulanmış RGB piksel manifesti saklanır. Mevcut `crop_v1` kesintisini kurtarmak için
ayrı TAG=`crop_v1_resume_t4`, RESUME_FROM_TAG=`crop_v1`, RECOVER_LEGACY_INPUTS=True
ve ALLOW_HARDWARE_TRANSITION=True kullanılır. Eski koşu değiştirilmez; optimizer,
epoch ve RNG durumu aktarılır. İlk hazırlık/kutu çıkarımı tekrar yapılmaz.
Eski per-image piksel kanıtı olmadığı ve L4→T4 precision/micro-batch değiştiği için
bu, açıkça kaydedilmiş devam deneyidir. Kaynak best/stale ve tarihsel skorlar korunur.
Yeni koşuların varsayılan TAG'i `crop_pixels_v2` olur.

- [x] Kutu seçimi, sınırlar, belirsizlik ve cache koruma testlerini önce çalıştır.
- [x] Ayrı `pipeline.py` modülünde hazırlama/eğitme/değerlendirme komutlarını yaz;
  eski eğitim modüllerinin algoritma imzasını değiştirme.
- [x] `Training_Colab_Pipeline_8K.ipynb`: ortam, eski 8K kontrolü, küçük doğrulama
  önizlemesi, tüm eğitim/doğrulama kutuları, eğitim ve isteğe bağlı final analiz.
- [x] Küçük sentetik kontroller ve bağımsız kod incelemesi; gerçek eğitim
  notebook'u çalıştıracak kullanıcıya bırakılır. Eğitim yapılmadan iyileşme iddia edilmez.

Yerel kontrol: altı pipeline testi, mevcut 18 deney/analiz testi; gerçek dedektör
ağırlığı tek görüntüde GPU inference ile çalıştı. Bu son kontrolde kullanılan tür
önceliği sentetiktir; hedef seçim başarısı veya tam pipeline başarısı ölçülmüş değildir.
Bağımsız incelemede gerçek processor ile koordinat/etiket dönüşümü ve sahte CUDA
ile gerçek score/analyze üzerinden aynı kimlikli doğrulama/test raporları kontrol
edildi. Tam Colab eğitimi ve iyileşme sonucu henüz yoktur.
