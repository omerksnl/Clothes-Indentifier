# Pipeline v2 — yerel doğrulama, 11 Aralık 2026

Eğitim ve doğrulama tamamlandı. V2, eski pipeline karşısında toplam macro-F1
iyileşmesi göstermedi. Tür doğruluğu arttı; renk hatası ve bazı detaylar kötüleşti.

| Yöntem | Macro-F1 | Tür doğruluğu | Tüm bilinen ayrık alanlar doğru | RGB MAE ↓ |
|---|---:|---:|---:|---:|
| Tam görüntü 8K | 0,645101 | %78,00 | %25,33 | 33,615 |
| Pipeline v1 | 0,661670 | %78,33 | %32,33 | 31,365 |
| Pipeline v2 yerel | 0,661123 | %79,33 | %30,67 | 33,002 |

Aynı 300 doğrulama fotoğrafı ve referans kullanıldı. V1→v2 tür doğrusu
235→238; tüm bilinen ayrık alanları doğru fotoğraf sayısı 97→92.
Yaka biçimi F1 0,5876→0,6504, kol uzunluğu 0,6711→0,7328 ve pile
0,7587→0,8547 yükseldi. Kumaş görünümü 0,4618→0,3159 ve pantolon uzunluğu
0,6388→0,5266 düştü. Özellik destekleri ve kapsamları CSV'de bulunur.

## Koşu

- Kod: `ec444543c`; kaynak veri: `d700aea20`.
- 8.383 eğitim, 300 doğrulama; 300 test çalıştırılmadı. API çağrısı yapılmadı.
- RTX 4050 Laptop, 6 GB VRAM; BF16, micro-batch 4, etkin batch 32, seed 423.
- Head LR 1e-3, encoder LR 1e-5, weight decay 1e-4; en çok 25 epoch, patience 5.
- 20 epoch tamamlandı; en iyi checkpoint 15. epoch. Model eğitimi 54,0 dakika;
  eğitim komutunun tamamı 56,3 dakika. Kutu hazırlığı 36,1, doğrulama komutu
  1,2 dakika. Üç aşama toplamı 93,6 dakika; indirme/ilk önizleme hariç.
- Kaydedilen eğitim tepe VRAM tahsisi 0,968 GiB; bu sürücü toplam kullanımı değildir.
- Doğrulamada 253 kırpım, 47 tam görüntü: 29 kutu görüntüyü kaplıyor,
  16 üst/alt belirsizliği, 1 hedef belirsizliği, 1 düşük tür güveni.

Kaynak checkpoint/split kimlikleri, değerlendirme referansları ve tahmin fotoğraf
üyeliği karşılaştırıldı. Best/last/history tutarlılığı doğrulandı. Eski Drive
dosyaları ve ana veri değiştirilmedi.

## Yorum ve sınırlar

Toplam fark −0,000547 macro-F1: v2 üstünlüğü yok. Kırpma kontrollerinin eklenmesi
özellik tahminlerinin tamamının iyileşeceği anlamına gelmiyor. İlk 24 doğrulama
önizlemesinde yanlış üst/alt hedef görülmedi; bu, 300 fotoğraf için kutu doğruluğu
veya IoU ölçümü değildir.

V1 L4/T4 ile devam ettirilmiş koşu; v2 tek RTX 4050 üzerinde farklı micro-batch
ve paket sürümleriyle eğitildi. Kaynak ortam Torch 2.14.1+cu130, yerel ortam
Torch 2.7.1+cu118. Bu tek seed kıyası yalnız kırpma değişikliğinin nedensel etkisini
ayırmaz. Tam görüntü baseline'ı yerelde yeniden tahmin edildi. Eski test daha önce
incelendiğinden gelecekteki değerlendirme dokunulmamış test olarak sunulmamalı.

CSV: [özet](../reports/pipeline_v2_local_20261211/summary.csv),
[özellikler](../reports/pipeline_v2_local_20261211/features.csv).
Checkpoint ve ayrıntılı çıktılar `.cache/local_pipeline_v2/` altında yereldir;
Git'e model ağırlığı eklenmedi.
