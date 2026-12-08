# Güncel ortak veri

7.200 benzersiz ürün; Ömer, Bora ve Emir'in her birine 2.400 seçim.
5.991 fotoğraf etiketli, 9 dışlanmış; Bora ve Emir'de 600'er fotoğraf etiketleme bekliyor.
20261208 stok dağılımı ve kişi kotaları `data/README.md` içindedir.

Ortak kök güncel kaynaktır; kişisel alt klasörler 2.400'er seçim/görev görünümüdür.
Etiketlenmeyen fotoğraflara sahte etiket satırı eklenmez. Değişiklik sonrası
ilgili kişisel CSV/Label Studio görünümü ve manifest eşitlenir.
Geçmiş AI teslimleri değiştirilmez; bu turun ilk çıktısı `ai_labels_20261208.csv` olur.
Önceki 5.392 fotoğrafın ekip AI incelemesi korunur; Ömer'in yeni 599 AI etiketi
Bora'nın incelemesini bekler. Kaynak görevi reviewed değildir.
Yeni tur aralığı **1800:2400**; paketler `data/etiketlenecek/KISI/` altındadır.
