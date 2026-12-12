# Ortak etiketleme verileri

20261212 turu tamamlandı: yeni 1.800 fotoğrafın tamamı görsel AI ilk geçişinden geçti.
Geçerli fotoğraflar etiketlendi; kapsam dışı/geçersiz olanlar gerekçeli dışlandı.

| Kişi | Seçilmiş | Etiketli | Dışlanmış | Etiketleme bekleyen |
| --- | ---: | ---: | ---: | ---: |
| Ömer | 3.600 | 3.591 | 9 | 0 |
| Bora | 3.600 | 3.587 | 13 | 0 |
| Emir | 3.600 | 3.596 | 4 | 0 |
| Toplam | 10.800 | 10.774 | 26 | 0 |

Bu sayılar insan doğrulaması veya yeni turun bağımsız çapraz incelemesinin tamamlandığı anlamına gelmez.
**Yeni 20261212 turunun bağımsız incelemesi bekliyor.** Önceki fotoğrafların mevcut AI inceleme kanıtları korunmuştur.

Ortak kök `etiketli/` güncel kaynaktır. Kişisel `omer/`, `bora/`, `emir/` görünümleri
3.600 seçim içerir. Yeni turun kapsamı kişisel `selection.csv` içinde **3000:3600**
aralığıdır. İlk AI teslimi kişisel `ai_labels_20261212.csv` dosyasında korunur.
Etiketleme tamamlandığı ve tablolar doğrulandığı için eski bekleyen paketler kaldırıldı;
kaynak paketlerinin hazırlık commit’i `451b373fd` üzerinden geçmişe erişilebilir.

Kaynak sınıfı ve nadir özellik ipuçları görsel etiket sayılmadı. Tür dağılımı etiketlere
zorla uygulanmadı. Seçilmiş fotoğraflar değiştirilmeden işlendi; alternatif galeriler
ayrı etiketli örnek sayılmaz. RGB renkleri hedef kıyafetten işaretlenen noktalardan
örneklendi. Belirsiz/görünmeyen ayrımı ve kaynak düzeltmeleri kayıtlarda bulunur.

Kapsam ve sonuçlar `../reports/data_expansion_20261212/` altındadır.
Rehber `../docs/data_labeling.md` ve `../docs/etiketleme_rehberi.png`.
Yeni turda ücretli API, eğitim veya GPU çıkarımı yapılmadı. Dondurulmuş eğitim
snapshotları, validation/test ayrımları ve checkpointler değiştirilmedi.
