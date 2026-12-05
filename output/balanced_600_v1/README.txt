Güncel düzeltme: 5 Aralık 2026, ai_repair_v1.
İlk seçim 600 ürün: kaynak sınıfına göre 6 tür × 100; her türde 50 kadın + 50 erkek.
599 görevde düzeltilmiş AI tahmini var. Katlı ürün yığını olan tek görev dışlandı.
Güncel CSV dosyaları ZIP içinde corrected_labels/ altında; repoda data/annotations/current/balanced600_v1/.
Önceki 151 yerel dönüşüm hatası kurtarıldı. Tahminler insan onayı değil, needs_review durumundadır.
Label_Studio_600_Colab.ipynb dosyasını Colab’a yükle. İlk üç kod hücresini sırayla çalıştır.
İkinci hücre bu ZIP’i ister; Drive’da saklar ve 600 fotoğrafı doğrular.
Eski zara_pilot_v1 projesinden ayrı balanced_600_v1 çalışma klasörü kullanılır.
Tek kişi sunucuyu açar; ekip aynı bağlantıda çalışır.
Her görev seçilen TEK fotoğrafın etiketidir; diğer galeri fotoğrafları etiketlenmiş sayılmaz.
Görünmeyen özellikler tahmin edilmemeli; kalan inceleme konuları corrected_labels/review_queue.csv içinde.
Rehber: docs/etiketleme_rehberi.png. Label Studio formu değiştirilmedi.
İnsan ve AI teslimleri ayrı saklanır. Bu paket AI isteği göndermez.
Yeni teslimlere eski Zara-only merge komutunu uygulamayın; bu tur ayrı saklanır.
Önceden açılmış insan etiketleme oturumunun üzerine yazmayın; bu paket yereldeki dağıtım kopyasını günceller.
