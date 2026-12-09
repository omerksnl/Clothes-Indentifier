# Ortak etiketleme verileri

| Kişi | Seçilmiş | Etiketli | Dışlanmış | Yeni etiketlenecek |
| --- | ---: | ---: | ---: | ---: |
| Ömer | 3.000 | 2.991 | 9 | 0 |
| Bora | 3.000 | 2.400 | 0 | 600 |
| Emir | 3.000 | 2.398 | 2 | 600 |
| Toplam | 9.000 | 7.789 | 11 | 1.200 |

20261209 turu: herkese **6 tür × 100 yeni ürün**. Her türde **50 kadın / 50 erkek**;
kişi başına yeni 300 kadın / 300 erkek. Türler: tshirt, shirt, trousers,
sweatpants, sweater, sweatshirt. Bunlar kaynak seçim sınıflarıdır; görsel etiketler
kotayı korumak için değiştirilmez.

| Kaynak | Ömer | Bora | Emir |
| --- | ---: | ---: | ---: |
| Koton | 168 | 192 | 211 |
| DeFacto | 165 | 153 | 158 |
| Loft | 120 | 108 | 91 |
| LC Waikiki | 122 | 122 | 115 |
| Mango | 25 | 25 | 25 |

Kişisel yeni aralık **2400:3000** (Python dilimi). Önceki 2.400 seçim/görev korunur.
Ömer’in 600’ü işlendi: 597 etiketli, 3 dışlanmış; Bora’nın incelemesini bekler.
Yeni bekleyen paketler `etiketlenecek/bora/` ve `emir/` altında 600’er görevdir.
Kişisel `etiketli/KISI/` görünümleri toplam 3.000'er seçim/görev içerir.
Her görev tek seçilmiş fotoğrafa aittir; galeri alternatifleri korunur ve ayrı
veri diye sayılmaz. Yeni ürünler/fotoğraflar önceki turlar ve kişilerle çakışmaz;
seçimde önceki seçilmiş ürünlerin alternatif galeri hash'leri de engellenir.

Ortak kök `etiketli/` güncel kaynaktır. Önceki tur incelemesinin düzeltmeleri ve Ömer’in 597 yeni etiketi
çalışma CSV’lerine işlendi; kalan 1.200 kaynak görevi etiketli sayılmadı. Kaynak önerileri
`retailer-seed-unreviewed` işaretlidir. Bu turun ilk AI çıktısı
`ai_labels_20261209.csv` olarak ayrı kaydedilir; geçmiş teslimler değiştirilmez.

`review_status.json` içindeki 7.192 geçerli ekip AI incelemesi korunur: Emir'in
20261208 turu ve geri alınan tek Ömer fotoğrafı da incelendi. Yeni 597 Ömer etiketi
bu onaya dahil değildir. İnsan doğrulaması iddia edilmez.
Raporlar: `inceleme/omer/ozet_tur20261208.md` ve `ozet_etiketleme_20261209.md`.

Ham havuz `raw/` altında 17.000 üründür. Yeni seçime üç yeni mağaza da dahildir.
Mankenli/flat lay alternatifleri varsa galeriden kontrol edilir; sunum dosya
adından veya galeri sırasından etiketlenmez. Rehber: `docs/data_labeling.md` ve
`docs/etiketleme_rehberi.png`. ZIP gerekirse `package-existing` ile yerelde üretilir;
ZIP dosyaları Git'e eklenmez. Bu tahsiste API, eğitim veya yeni scraping yapılmadı.
