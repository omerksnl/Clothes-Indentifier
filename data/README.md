# Ortak etiketleme verileri

## Güncel durum — 12 Aralık 2026

| Kişi | Mevcut seçilmiş | Etiketli | Dışlanmış | Yeni bekleyen |
| --- | ---: | ---: | ---: | ---: |
| Ömer | 3.000 | 2.991 | 9 | 600 |
| Bora | 3.000 | 2.988 | 12 | 600 |
| Emir | 3.000 | 2.996 | 4 | 600 |
| Toplam | 9.000 | 8.975 | 25 | 1.800 |

Yeni turla birlikte 10.800 farklı ürün ayrılmıştır; etiketli fotoğraf sayısı henüz
8.975'tir. Önceki 9.000 seçim `etiketli/` kökünde, yeni görevler
`etiketlenecek/omer/`, `bora/`, `emir/` altında ayrı tutulur. Kişi başına mevcut
3.000 ve yeni 600 görev vardır. Yeni görevler eski kişisel CSV'lere henüz eklenmedi;
`3000:3600` aralığı varmış gibi okumayın. Klasör içindeki `selection.csv` yeni turun
600 kimliğini belirler. Eski etiketleri ve AI inceleme kanıtını koruyun.

## 20261212 hedefli tur

Seçim, mevcut eğitim kimliklerine ait etiketlerdeki az temsil edilen tür ve
özelliklere göre yapılır. Doğrulama/test etiketleri veya hata sonuçları seçimde
kullanılmaz. Tür başına 100 ve 50/50 cinsiyet kotası bu tur için geçerli değildir;
kesin dağılımlar kişisel `manifest.json` dosyalarındadır.

Kaynak ürün adı ve `scraped_*` alanları yalnız seçim ipucudur. Görevlerdeki
`retailer-seed-unreviewed` tahminler görsel etiket değildir. Yeni 1.800 fotoğrafın
hiçbiri etiketlenmiş veya incelenmiş sayılmaz. İlk AI çıktısını
`ai_labels_20261212.csv` olarak ayrı saklayın; kaynak tahminleriyle ortak etiketli
CSV'leri değiştirmeyin. Çapraz inceleme sırası Ömer → Bora → Emir → Ömer'dir.
Etiketli olmak insan doğrulaması anlamına gelmez.

Her görev tek yeni ürünün tek seçilmiş fotoğrafıdır. Alternatif galeri görselleri
korunur, ayrıca etiketli örnek diye sayılmaz. Mankenli/flat lay ayrımını galeri
sırasından veya dosya adından çıkarmayın. Seçilmiş fotoğraftaki hedef kıyafeti
etiketleyin; renkleri arka plandan almayın. Türü veya diğer etiketleri kotaya
uymak için değiştirmeyin. Belirsiz özellikleri tahmin etmek yerine rehberdeki
belirsizlik değerlerini kullanın.

Kontroller mevcut ürün ailelerini, ayrılmış ürünlerin tüm galeri SHA256'larını
ve seçilmiş fotoğraflar arasında pHash + yakın RGB piksel benzerliğini kapsar.
Bu kontroller her benzer ürünü bulma veya tüm fotoğrafların kusursuzluğunu garanti
etmez. Ayrıntılar ve eğitim kapsam sayımları:
`../reports/data_expansion_20261212/`.

Ham havuz 17.000 üründür; bu tur mevcut havuzdan ayrılır. Yeni indirme, eğitim
veya ücretli API çağrısı yapılmaz. Rehber `../docs/data_labeling.md` ve
`../docs/etiketleme_rehberi.png`. ZIP gerekirse mevcut `package-existing` komutuyla
yerelde üretilir; ZIP dosyaları Git'e eklenmez.
