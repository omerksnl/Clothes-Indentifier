# Etiketleme verileri

| Klasör | İçerik | Sıradaki işlem |
| --- | --- | --- |
| `etiketli/omer/` | İlk 600 seçim; 598 AI etiketli, 2 dışlanmış | Bora kontrol edip hataları burada düzeltir |
| `etiketlenecek/bora/` | Bora'nın yeni 600'ü; yalnız kaynak önerileri | Ömer'in verisini düzelttikten sonra etiketler |
| `etiketlenecek/emir/` | Emir'in yeni 600'ü; yalnız kaynak önerileri | Bora'nın verisini düzelttikten sonra etiketler |
| `inceleme/bora/` | Bora'nın Ömer verisine yaptığı inceleme ve değişiklikler | Değişiklik kaydı ve açık sorunlar |
| `inceleme/emir/` | Emir'in Bora verisine yaptığı inceleme ve değişiklikler | Değişiklik kaydı ve açık sorunlar |
| `arsiv/` | Eski 600'lük denemeler ve karar kayıtları | Karşılaştırma; güncel veri yerine kullanılmaz |
| `raw/` | Fotoğraflar ve mağaza kaynak tabloları | Kaynaklar korunur |
| `annotations/`, `combined/`, `processed/` | Eski Zara pilotu ve onun eğitim araçları | Yeni 600'lük devirlerden bağımsızdır |

`etiketli` ilk etiketlemenin yapıldığını belirtir; insan onayı veya altın veri demek değildir.
Yeni 600 tamamlanınca kendi klasörünü `etiketlenecek/<isim>` altından `etiketli/<isim>` altına taşı.
Seçim listesi, manifest, bütün fotoğraf kimlikleri ve AI köken bilgileri birlikte korunur.
Klasör isimleri ASCII: `omer`, `bora`, `emir`.

İşleyiş ve model promptu: `docs/annotation_review_prompt.md`.
