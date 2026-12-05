# V2 — 600 fotoğrafın doğrudan görsel ilk geçişi

Codex, seçilmiş 600 fotoğrafı doğrudan görüntüleyerek özellik ve konum kararlarını
kaydetti. Yeni API batch'i kullanılmadı. Bu klasör güncel çalışma kopyasıdır.
İnsan onayı veya bütün çizimleri tamamlanmış altın veri değildir; AI kökeni ve
needs_review korunur.

Bu set V2 olarak kullanılır. Önceki API batch sonuçları karşılaştırma için
data/annotations/submissions/openai/balanced600_batch_v2/ altında korunur.

- 600 seçimin tamamı dataset_index.csv içinde; 598 fotoğrafta etiket var.
- 2 katlı ürün yığınında hedef güvenilir biçimde seçilemedi. excluded_photos.csv
  gerekçelerini tutar; bu fotoğraflara etiket uydurulmadı.
- labels.csv / ai_labels.csv güncel etiketlerdir.
- label_studio_predictions.json 600 görevi, 598'inde AI tahminini içerir.
- direct_decisions.json fotoğraf bazında kaydedilmiş ilk geçiş kararlarıdır.
- model_predictions.json yapılandırılmış doğrudan etiketleri içerir.
- review_queue.csv belirsiz alanları ve eksik/tekrar kontrol gerektiren bölgeleri
  tutar. Bir fotoğrafta birden fazla kayıt olabilir; satır sayısı hatalı fotoğraf
  sayısı değildir.
- proposed_regions_not_applied.json konum noktalarından türetilmiş, görsel olarak
  doğrulanmamış kutu önerileridir. Bunlar labels.csv veya Label Studio tahminlerine
  çizim olarak uygulanmadı. Özellikle kolları, bazı yaka açıklıklarını ve desen
  örneklerini tamamlamak için insan incelemesi gerekir.

Kullanıcının isteğiyle ilk geçiş bütçesi fotoğraf başına 30 saniye, zor örnek için
ek inceleme sınırı 20 saniye olarak belirlendi. Tek tek gerçek süreler ölçülmedi;
bu değerler süre hedefidir. Netleşmeyen alanlar unknown/not_visible bırakıldı.
Kalıp ve lif/yüzde bilgisi kaynaktan korunur; fotoğraftan yüzde tahmini yapılmaz.
scrape_corrections.csv yalnız kaynakla fark önerisidir; ham mağaza kayıtlarına
otomatik uygulanmadı.

Görsel karar kayıtları ve tekrar üretim kodu:
data/annotations/submissions/direct_ai/balanced600_v2/

Repo kökünde tekrar üretim:

```powershell
python data/annotations/submissions/direct_ai/balanced600_v2/build.py
```

Ana Label Studio paketi output/balanced_600_v1/ altında güncellendi. Önceden
açılmış insan etiketleme oturumları bu işlemle değiştirilmedi.
