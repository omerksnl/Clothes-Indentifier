# Eğitim sorunları ve alınan önlemler

Bu kayıt sorun çıktıkça güncellenir. Kod kontrolünün geçmesi, Colab'da tam eğitimin
tamamlandığı anlamına gelmez. Son güncelleme: 10 Aralık 2026.

| Belirti | Neden / açıklama | Çözüm ve tekrarını önleyen kontrol |
|---|---|---|
| `experiment.py` checkout içinde bulunamadı | Colab eski veya eğitim kodu içermeyen commit'i açtı | Notebook kod/veri commit'ine sabitlendi; bootstrap dosya ve commit kontrolü yapıyor. |
| Classical 70 dakika sessiz çalıştı | Önceki çok başlıklı classical eğitim yolu pahalıydı; CPU kullanımı beklenen tasarım, süre tahmini ölçüme dayanmıyordu | Önbellekli HSV/HOG/LBP, doğrusal SGD-hinge başlıkları, ara kayıt ve ilerleme çıktısı kullanılıyor. Gerçek süre raporlanıyor. |
| `Data/code/settings changed` ve `code_sha256` hataları | Eski koşu yeni veri/kod/ortam ile aynı klasörde açıldı; bazı eski hash farkları yalnız metadata kaynaklıydı | Koşu farkları açıkça yazdırılıyor. Yalnız doğrulanmış eski metadata geçişleri kabul ediliyor; gerçek değişiklikte yeni tag/çıktı gerekiyor. 3K/5K arşivleri ve 8K ayrı. |
| Frozen 8 saniyede bitti; fine-tune epoch 5'ten başladı | İlki tamamlanmış koşunun tekrar kullanılması, ikincisi checkpoint'ten devam; yeni tam eğitim değildi | Yeniden kullanım ve devam edilen epoch açıkça yazdırılıyor. Baştan deney için yeni tag gerekiyor. |
| Ekipçe incelenmiş veri yeniden inceleme bekliyor göründü | Ham AI etiketinin `needs_review` durumu, güncel çapraz inceleme kanıtından ayrıydı | Eğitim per-photo hedef fingerprint'ine bakıyor; insan onayı uydurulmadan ekip AI incelemesi kabul ediliyor. Yeni teslimler kendiliğinden onaylanmıyor. |
| GPU yerine yüksek RAM/CPU runtime açıldı | Colab'da GPU tahsis edilmemişti | 8K ön kontrolü eğitim başlamadan CUDA gerektiriyor. |
| T4'te BF16 seçildi | BF16 emülasyon desteği yerel donanım desteği gibi değerlendirildi | CUDA capability kontrolü eklendi: T4 FP16; uygun L4/A100 BF16. Donanım birim testi mevcut. |
| Küçültülmüş micro-batch testte kullanılmıyordu | Test CLI çağrısı ayarı iletmiyordu | 8K test hücresi micro-batch'i geçiriyor; notebook smoke kontrolü bunu doğruluyor. |
| Farklı GPU'da devam eden HP koşuları karışabilirdi | Donanım kanıtı ezilebilir ve tamamlanmış aday farklı GPU'dan tekrar kullanılabilirdi | Checkpoint'ten önce donanım/geçmiş kontrolü; HP'de referans ve adayın her epoch'u kontrol ediliyor. Dosyaları koruyan regresyon testi eklendi. |
| Frozen adayın süresi referanstan çok kısa | Referans özellik cache'ini doldurabilir; aday sıcak cache'i kullanır | `timing_context` CSV'de tutuluyor. Bu süre farkı yalnız LR etkisi olarak yorumlanmıyor. |
| 8K `Previously separate products now share a group` | Gri pHash benzer siluetli farklı ürünleri eşledi; yeni fotoğraflar bileşenleri zincirleme birleştirdi. Bildirilen pantolon grubunda 39 ayrı ürün kimliği vardı | pHash artık yalnız aday buluyor; 64×64 RGB'de ortalama mutlak fark ≤3 ve kanal farkı >12 olan piksel oranı ≤%1 koşulları da aranıyor. Ürün ailesi/SHA/manuel alias bağları korunuyor. Aynı siluet–farklı renk ve aynı piksel–farklı dosya testi eklendi. Gerçek split çakışması hâlâ durdurulur; sabit değerlendirme fotoğrafları değiştirilmez. |

## 10 Aralık split düzeltmesinin sınırı

Renkli piksel doğrulaması, yalnız siluet benzerliğinin kopya kanıtı olmadığını
uygular. Bu, tüm benzer ürünleri bulan bir yöntem değildir; bilinen ürün ailesi,
aynı dosya SHA'sı ve açık alias ilişkileri ayrıca korunur. Gruplama kuralı
`splits.json` içine sürümlü olarak yazılır. Eğitim kodu imzası değişir; eski öğrenilmiş
durum yeni kodla uyumluymuş gibi gösterilmez. Bu 8K hata `prepare` aşamasında,
eğitim başlamadan oluştu. Eski 3K/5K Drive dosyaları değiştirilmez.

Doğrulama: 8.983 gerçek fotoğraf yeniden gruplandı; bildirilen beş farklı pantolon
beş ayrı grupta kaldı. Sentetik siluet/piksel regresyonu ve 18 mevcut deney testi
geçti. Git'teki tarihsel veriden yeniden oluşturulan split, 600 değerlendirme kimliği
ve eski eğitim sırası korunarak genişledi. Bu yeniden oluşturma, kullanıcının gerçek
Drive split dosyasının okunup doğrulandığı anlamına gelmez; Colab'da güncellemeden
sonra hata alınan ön kontrol hücresi (`prepare`) tekrar çalıştırılmalıdır.

## 10 Aralık — tamamlanmış 8K notebook incelemesi

Kullanıcının indirdiği `Training_Colab_8K.ipynb` çıktılarında 8.383 eğitim,
300 doğrulama, 300 test, L4/BF16 ve seed=423 görülüyor. Üç ana eğitim, üç ek HP
koşusu ve test/analiz hücreleri sonuç üretmiş; kaydedilmiş hata çıktısı yok.
Algoritma imzası `11f6a2483f6c7bf720bdd209c6d4c9e51e03835efb7cf437cc3883fca014db9b`.
Classical uyarıları `ConvergenceWarning`: bazı başlıklar 100 iterasyon sınırına
ulaşmış; çalışma çökmemiş. Bu, yakınsamanın tamamlandığı iddiasını sınırlar.

**Açık yöntem sorunu — frozen HP başlangıç rastgeleliği:** `train_neural` seed'i
özellik cache'i hazırlanmadan önce ayarlıyor. Cache boşsa `frozen_features` içindeki
ResNet kurulumu ve DataLoader iteratorü Torch RNG durumunu tüketiyor; sıcak cache
bu adımları atlıyor. Head'ler daha sonra kuruluyor. Dolayısıyla aynı seed, soğuk
cache referansı ile sıcak cache HP adayında aynı başlangıç ağırlıklarını garanti
etmiyor. Süre farkına ek olarak bu iki frozen HP kıyasının nedensel yorumu da
sınırlı. Yalnız LR/weight decay etkisi ölçüldü diye raporlanmamalı.

Sonraki deney sürümünde cache hazırlığının RNG'den izole edilmesi veya head
kurulumundan önce durumun eşitlenmesi ve frozen referans/adayların birlikte yeniden
koşulması gerekiyor. Mevcut tamamlanmış 8K algoritması/checkpoint'leri bu inceleme
sırasında değiştirilmedi. Fine-tune encoder-LR koşuları frozen cache yolunu kullanmaz;
orada doğrulama F1 0.644045 → 0.676854; tek seed ile sınırlı bir bulgudur.

## 10 Aralık — pipeline kesintisi, girdi imzası ve L4 → T4

Runtime yeniden başladıktan sonra kutu protokolü aynı ve yeni kutu sayısı 0 kaldı;
son kayıtlı epoch 9. Eski koşu L4/BF16/micro-batch16, yeni runtime T4 idi.
Eski imza PNG dosya baytlarını kullanıyordu. Aynı piksellerin farklı PNG
metadata/sıkıştırmasıyla farklı hash alabildiği testte gösterildi; ancak eski
koşunun per-image piksel kaydı olmadığı için kullanıcıdaki farkın kesin nedeni
ve geçmiş piksellerin bire bir eşitliği sonradan kanıtlanamıyor.

`pipeline_resume.py` bu nedenle ayrı bir devam koşusu açar. Ebeveyn dosyaları
değişmez; doğrulanan best/last/history, optimizer ve RNG checkpoint durumu kopyalanır.
Güncel girdiler orijinal görüntü ve kayıtlı kutuyla piksel düzeyinde doğrulanır;
RGB boyut/piksel imzası ve sıralı girdi manifesti dondurulur. Gerçek piksel,
kutu, sıra, etiket veya ayar değişikliği durdurulur. İlk kopyalamadan sonraki
tekrarlar ebeveynden yeniden başlamaz; devam koşusunun kendi checkpoint'ini kullanır.

L4→T4 geçişi yalnız açık `--allow-hardware-transition` ile devam katmanında
izinlidir. Eski GPU geçmişi korunur; geçiş ayrıca yazılır. Eski eğitim modülleri
ve 8K algoritma imzası değişmez. Etkin batch 32 olsa da micro-batch bazlı
maskeli/ağırlıklı loss normalizasyonu ve precision değişimi gradyanları etkileyebilir.
Bu, karışık donanımlı devam deneyidir; tek donanımlı tam kontrollü tekrar sayılmaz.
Önceki best/stale ve doğrulama geçmişi aynen aktarılır; tarihsel skorlar yeni
piksel manifestinde tekrar ölçülmüş gibi sunulmaz. Best/last/history tutarsızsa
otomatik onarım yapılmaz; dosyalar korunur.

Yeni sorun kaydında hata mesajı, veri/kod sürümü, kullanılan GPU, kök neden,
yapılan düzeltme ve gerçek doğrulama sonucu tutulmalı. Eksik bilgi tahminle doldurulmaz.
