Güncel sürüm: balanced600_v2 — Codex doğrudan görsel ilk geçişi.
İlk seçim 600 ürün: kaynak sınıfına göre 6 tür × 100; her türde 50 kadın + 50 erkek.
598 görevde doğrudan görsel AI etiketi var. Hedefi belirsiz iki katlı ürün yığını ayrıldı.
Güncel CSV dosyaları ZIP içinde corrected_labels/ altında; repoda data/annotations/current/balanced600_v2/.
API batch çıktısı yerine bu set V2 olarak kullanılır. Tahminler insan onayı değil, needs_review durumundadır.
Süre bütçesinde netleşmeyen kutular uygulanmadı; proposed_regions_not_applied.json yalnız öneridir.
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
