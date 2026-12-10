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

Yeni sorun kaydında hata mesajı, veri/kod sürümü, kullanılan GPU, kök neden,
yapılan düzeltme ve gerçek doğrulama sonucu tutulmalı. Eksik bilgi tahminle doldurulmaz.
