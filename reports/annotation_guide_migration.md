# Etiketleme rehberine uyarlama — 30 Kasım 2026

Görsel referans: [Ekibin son rehberi](../docs/etiketleme_rehberi.png).

Güncel havuzdaki 266 Zara fotoğrafı incelendi: 107 insan ve 159 AI kaynaklı kayıt.
İlk etiket kaynağı korunur. Yeni çizimler ve değişen değerler `ai_checked`, inceleyen
`codex_visual_guide_20261130` olarak kaydedilir; yeni insan doğrulaması sayılmaz.
Değişmeyen insan doğrulamaları korunur. Belirsiz / görünmeyen değerler maskeli kalır.

- 1.082 genel özellik değeri düzeltildi. Başlıca konular kumaşın dış yüzeyi, desen–baskı ayrımı, kapüşon, yaka, paça ve renkler.
- Bölge tablosu rehberdeki kutu / nokta düzenine göre yenilendi; güncel 1.664 bölge var. Kol kutuları uzun referans kutularıdır; segmentasyon maskesi değildir.
- Bel tipi ve ön pile ayrı özelliklerdir. Düğmeli / fermuarlı ve bağcıklı birlikte seçilebilir; kapamasız bunlarla birleşmez. Ön pile için büzgü ve ütü çizgisi kullanılmaz.
- Renk RGB değerleri ilgili fotoğraftaki işaretlenen pikselden alınır. Öncelikler ana renklere aittir; ışık / gölge tonları ek renk yapılmaz.
- 182 özellik belirsiz veya görünmüyor kaldığı için inceleme kuyruğundadır. Bunlar hata uydurularak doldurulmadı; görselin sağlamadığı bilgi eğitim hedefi değildir.
- Fotoğrafı bulunmayan 70 eski H&M kaydı ham ve aktif etiket tablolarından çıkarıldı. Güncel tüm fotoğraf yolları mevcut dosyalara bağlanır.

## Güncel dosyalar

İnsan ve AI kaynakları `data/annotations/current/human_labels.csv` ve
`ai_labels.csv` içinde ayrı tutulur. `scope`, ürün, fotoğraf, özellik ve bölge
satırlarını ayırır. Birleşik eğitim tabloları bunlardan yeniden üretilir.
Kararlar, eski değerler, fotoğraf hashleri ve köken bilgisi
`data/annotations/guide_review.json` içindedir. İlk ekip / API teslimleri ve eski
pilotun sabit anlık görüntüsü tarihsel kanıt olarak değiştirilmedi.

Sonraki Label Studio teslimleri güncel tabloları da yeniler. Böyle bir teslimden
sonra eski geçişi yeniden uygulamak engellenir. `python -m src.dataset.curate`
güncel tabloları kayıpsız ve aynı sonuçla yeniden üretir.

## Doğrulama

70 ilgili test geçti: dışa aktarma / birleştirme, eski görev uyumluluğu, Bel tipi
çoklu seçimi, köken ayrımı, gerçek piksel RGB eşleşmesi, tekrar üretim ve sonraki
ekip değişikliklerinin korunması dahil. Aktif fotoğraf bağlantıları ve yeniden
üretimin aynı sonucu vermesi ayrıca kontrol edildi. Yeni model eğitilmedi.

Draw.io son kaynakları yerelde kalır ve Git tarafından dışlanır; paylaşılacak
referans PNG'dir. Eski kılavuz kopyaları ve ayrı tür dosyaları kaldırıldı.
