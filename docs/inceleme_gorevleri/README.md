# 8 Aralık 2026 — inceleme görevleri

Bu tur yalnız mevcut verinin incelemesi ve kayıt düzeltmesidir. Yeni ürün seçilmez,
yeniden ilk etiketleme yapılmaz. Başlangıç commit'i `e4adce04`:
5.400 seçim = 5.392 etiketli + 8 dışlanmış; bekleyen etiketleme yok.
Geçerli ekip AI incelemesi 4.192 fotoğrafı kapsar. Aşağıdaki görevler henüz yapılmış sayılmaz.

| Sorumlu | Açık görev | Prompt |
| --- | --- | --- |
| Ömer / bu chat'in modeli | Emir'in yeni 600'ünü görsel incele ve düzelt | [omer.md](omer.md) |
| Bora / kendi modeli | Kendi bir renk düzeltmesindeki reviewer kaydını eşitle; tamamlanan Ömer incelemesinin kayıtlarını doğrula | [bora.md](bora.md) |
| Emir / kendi modeli | Bora'nın yeni 600'ünün eksik görsel incelemesini tamamla; kendi 10.920 satırındaki eksik kökeni düzelt | [emir.md](emir.md) |

Her kişi yalnız kendi promptunu modeline gönderir. Çalışan modelin gerçek kimliği
kaydedilir; eski etiketi üreten modelin kimliği değiştirilemez. Ücretli API/eğitim yok.

Emir, kendi köken alanlarını önce düzeltip pushlasın. Ömer görsel incelemeyi yapabilir;
teslimi birleştirirken Emir'in bu metadata düzeltmesini korusun. Bora'nın küçük kayıt
düzeltmesi bağımsızdır; Emir, Bora incelemesini teslim etmeden önce son pushu alsın.
Ortak CSV/manifest/review_status dosyalarında diğer kişinin güncellemeleri korunur.

Görev durumu kişinin `data/inceleme/KISI/gorev_20261208.md` teslim kaydında tutulur:
bekleyen / kısmen tamamlandı / tamamlandı. Sonuç dosyası gerçekten oluşmadan görev
tamamlandı sayılmaz. Önceki raporlar geçmiş kapsamı gösterir, yeni kapsamın yerine geçmez.

Tamamlanma koşulu: üç teslimin raporlanması, köken/reviewer tutarlılığı ve yalnız
gerçekten biten fotoğraf incelemelerinin kaydı. Sekiz dışlama korunursa tam inceleme
sonunda 5.392 etiketli fotoğrafın fingerprint'i geçerli olmalıdır; sayıya ulaşmak için
inceleme kaydı üretilmez. Dışlama/geri alma olursa sayılar gerekçeli güncellenir.
