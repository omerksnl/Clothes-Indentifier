# Etiketleme verileri

| Klasör | İçerik | Sıradaki işlem |
| --- | --- | --- |
| `etiketli/omer/` | İlk 600 seçim; 598 AI etiketli, 2 dışlanmış | Bora kontrol edip hataları burada düzeltir |
| `etiketlenecek/bora/` | Bora'nın yeni 600'ü; yalnız kaynak önerileri | Ömer'in verisini düzelttikten sonra etiketler |
| `etiketlenecek/emir/` | Emir'in yeni 600'ü; yalnız kaynak önerileri | Bora'nın verisini düzelttikten sonra etiketler |
| `inceleme/bora/` | Bora'nın Ömer verisine yaptığı inceleme ve değişiklikler | Değişiklik kaydı ve açık sorunlar |
| `inceleme/emir/` | Emir'in Bora verisine yaptığı inceleme ve değişiklikler | Değişiklik kaydı ve açık sorunlar |
| `raw/` | Fotoğraflar ve mağaza kaynak tabloları | Kaynaklar korunur |
| `annotations/`, `combined/`, `snapshots/pilot_v1/` | Zara pilotu ve eğitim/sonuç doğrulamasının kullandığı kayıtlar | Yeni 600'lük devirlerden bağımsızdır |

`etiketli` ilk etiketlemenin yapıldığını belirtir; insan onayı veya altın veri demek değildir.
Yeni 600 tamamlanınca kendi klasörünü `etiketlenecek/<isim>` altından `etiketli/<isim>` altına taşı.
Seçim listesi, manifest, bütün fotoğraf kimlikleri ve AI köken bilgileri birlikte korunur.
Klasör isimleri ASCII: `omer`, `bora`, `emir`.

Kullanılmayan eski API denemeleri ve ara düzeltme kopyaları kaldırıldı.
Gerekirse Git geçmişindeki `2fbb7117` sürümünden incelenebilir.
İlk 600'ün güncel AI teslimi, kararları ve inceleme kuyruğu `etiketli/omer/` içinde korunur.

İşleyiş ve model promptu: `docs/annotation_review_prompt.md`.
