# Ömer — 20261209 yeni 600 ilk AI etiketlemesi

Kapsam: `data/etiketli/omer/selection.csv[2400:3000]`. 600 fotoğrafın tamamı üç ayrı
200'lük bölümde 30 görsel sayfasında incelendi. Kaydedilen orijinal-görüntü
kontrolleri ve tüm renk noktalarını içeren QA sayfaları sonuç dosyalarında tutuldu.
Bir alt model son doğrulama sırasında kullanım limitine ulaştı; kaydettiği 200
fotoğraf, 10 ham sayfa ve 5 renk-QA sayfası kapsamı tamdı. Ana model, tüm 600
kaydın yapısını ve aşağıdaki kontrolleri ayrıca tamamladı; eksik fotoğraf tamamlandı
gibi gösterilmedi.

Sonuç: **597 etiketli, 3 gerekçeli dışlama**. 14 görsel özellik incelendi; fit ve
lif bileşimi kaynakta korundu. 818 renk noktası orijinal pikselden örneklendi.
440 yerelleştirilmiş özellik bölgesi var; tüm bölgeler tamamlanmış değildir.
Eksik/kararsız bölgeler `review_queue.csv` içindedir. Şablon kutu üretilmedi.

| Dışlanan fotoğraf | Gerekçe |
| --- | --- |
| koton_7wal10491ik_b58ce895c7 | Üç galeri görünümü de köpek kıyafeti; insan kıyafetleri kapsamı dışında. |
| koton_4wak10001ek_0be5680184 | Seçilmiş dış çekimde hedef mavi sweatshirt kaban altında kalıyor. |
| loft_lf2044117_ae95a4960d | Mevcut tek kare tam kadraj kumaş makrosu; kıyafet biçimi görünmüyor. |

Mavi sweatshirtün kurtarılabilir alternatifleri:
`koton_4wak10001ek_e0d277145b` (ön slogan ayrıntısı) ve
`koton_4wak10001ek_9457f997bf` (tam arka). Bu görüntülerin etiketleri görünmeyen
seçilmiş kareye taşınmadı; 600 görevin kapsamı değiştirilmedi. Galerileri korunur.

İlk AI çıktısı `data/etiketli/omer/ai_labels_20261209.csv` içinde değişmez snapshot
olarak tutulur. Çalışma CSV'si, kişisel görünüm, Label Studio verisi ve manifestler
eşitlendi. Yeni 597 etiket **Bora'nın incelemesini bekler**; üç dışlamayı da kontrol
etmelidir. Önceki AI incelemeleri yeni etiketleri onaylamaz. İnsan doğrulaması yoktur.

597 geçerli kaydın Label Studio dönüşü, bütün yeni renk pikselleri, 600 görüntünün
hash'i ve manifest bağları doğrulandı. Yeni etiketler öncesindeki satırlar ve
inceleme parmak izleri korundu; Bora'nın verisine dokunulmadı.
Ömer'in bekleyen paketi, kaynak/galeri bağlamının kalıcı 3.000 görev içinde korunduğu
doğrulandıktan sonra kaldırıldı. Bora ve Emir'in yeni 600'er görev paketi korunur.

Güncel toplam: **7.789 etiketli, 11 dışlanmış, 1.200 etiketleme bekleyen**.
Ücretli API ve eğitim yok. Fotoğraf başına süre ölçülmedi.

Görsel tür sayıları: shirt: 101, sweater: 106, sweatpants: 98, sweatshirt: 99, trousers: 102, tshirt: 91.
