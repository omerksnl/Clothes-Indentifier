# İlk 3k deneyi — doğrulanmış testler ve API v2

7 Aralık 2026. Eğitim commit'i `9c0b2d55`, seed 423, tag `fast_v2`.
2.995 eğitim, 300 doğrulama, 300 test ürünü. Doğrulama ve testin her birinde
altı kıyafet türünden 50'şer ürün var. Referanslar `team_ai_reviewed`.

Kullanıcının Colab notebook'u ve Drive'daki orijinal ham tahminler kontrol edildi.
Üç modelin 300 fotoğraflık testi zaten tamamlanmıştı. Tahminler yeniden puanlandı;
kayıtlı skorlarla fark < 1e-12, fotoğraf sırası ve hedef SHA256 değerleri eşleşti.
Yeniden eğitim veya test sonucuna göre checkpoint seçimi yapılmadı.

## Tam test — 300 fotoğraf

| Yaklaşım | Özellik macro-F1 ort. | Kayıtlı eğitim süresi |
| --- | ---: | ---: |
| HSV/HOG/LBP + doğrusal SVM/SGD | 0,4608 | 177,1 sn |
| Frozen ResNet-50 | 0,5460 | 228,1 sn |
| Fine-tuned ResNet-50 | 0,6123 | 3.207,2 sn |

GPU kaydına göre Tesla T4. Frozen 25 epoch; fine-tune 19 epoch, en iyi
validation skoru 14. epoch'ta; sonraki 5 epoch iyileşmeyince erken durdu.
Klasik yaklaşım CPU'da çalışır. Bazı SGD başlıkları 100 epoch sınırında
ConvergenceWarning vermiştir; bu kayıt saklandı, yakınsama garantisi verilmedi.

## Aynı 100 fotoğrafta dört yaklaşım

API altkümesi model sonuçlarına bakılmadan, sabit test içinden deterministik
ve dengeli seçildi: shirt/sweater/sweatpants/sweatshirt 17'şer; trousers/tshirt
16'şar. Kaynaklar 75 LCW, 25 Mango. Sunumlar 62 kişi üzerinde, 21 tek ürün,
17 serili. Üç yerel model de aynı 100 fotoğrafta ayrıca puanlandı.

**API için yalnız düzeltilmiş v2 partisi kullanılır.** Kullanıcının isteğiyle
ilk API partisi bu raporun skorlarına ve tahmin tablolarına dahil edilmedi.
İlk partinin maliyeti yalnız ayrı muhasebe kaydında korunur.

| Yaklaşım | Özellik macro-F1 ort. | Tür accuracy | Tüm bilinen sınıflandırma alanlarında tam eşleşme | RGB MAE (0–255; düşük iyi) |
| --- | ---: | ---: | ---: | ---: |
| Klasik SVM/SGD | 0,4926 | %52 | %11 | 44,83 |
| Frozen ResNet-50 | 0,5840 | %71 | %28 | **30,16** |
| Fine-tuned ResNet-50 | 0,6275 | **%77** | **%32** | 31,28 |
| GPT-5.4 mini v2, zero-shot | **0,6317** | %61 | %17 | 48,45 |

Ana skor, referansta en az iki sınıf bulunan özellik başlıklarının desteklenen
sınıflar üzerindeki macro-F1 ortalamasıdır; tür accuracy'si değildir. Unknown /
not_visible referanslar maskelenir. Bilinen hedefe verilen unknown cevabı hata
sayılır; değerlendirmeden çıkarılmaz. RGB ayrı metriktir.

### Özellik bazında macro-F1

| Özellik | Geçerli referans | Klasik | Frozen | Fine-tune | GPT v2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tür | 100 | 0,5144 | 0,7030 | **0,7589** | 0,5920 |
| Yaka açıklığı | 62 | 0,3996 | 0,4291 | 0,4728 | **0,5087** |
| Yaka tipi | 66 | 0,1605 | 0,3278 | 0,3639 | **0,6048** |
| Kol boyu | 56 | 0,6226 | 0,4631 | 0,4631 | **0,6526** |
| Desen | 100 | 0,4708 | 0,8416 | **0,9160** | 0,7589 |
| Kapüşon | 24 | 0,9889 | **1,0000** | **1,0000** | 0,8030 |
| Kumaş görünümü | 99 | 0,2972 | 0,4376 | 0,4771 | **0,4986** |
| Paça tipi | 29 | **0,5144** | 0,5091 | 0,4569 | 0,4000 |
| Pantolon boyu | 29 | 0,4167 | 0,5709 | **0,7232** | 0,4738 |
| Ön pile | 25 | 0,4444 | 0,4681 | 0,4681 | **0,7018** |
| Baskı/süsleme | 100 | 0,4475 | 0,4422 | 0,6401 | **0,7878** |
| Bel tipi | 24 | 0,6349 | **0,8158** | 0,7901 | 0,7981 |

## API protokolü ve maliyet

Model `gpt-5.4-mini-2026-03-17`; tüm özellikler ve renkler her fotoğraf için
birlikte istendi. V2'de desen açıkça kıyafetin kumaş yüzeyi olarak tanımlandı;
plain fabric = solid açıklaması eklendi ve pattern için not_applicable şemadan
çıkarıldı. Model/384 letterbox görsel/çıktı token limiti aynı kaldı.

İlk 6 fotoğraflık çalışırlık kontrolü aynı 100'ün içindedir; devamda 6 cache
cevabı kullanılıp yalnız kalan 94 gönderildi. Toplam **100/100 başarılı cevap**,
0 başarısız/sonucu belirsiz cevap. Desende 99 geçerli sınıf ve 1 unknown var;
accuracy %87, macro-F1 0,7589. JSON normalizasyonunda sınıf kaybı görülmedi.

V2 kullanımı: **107.600 giriş + 10.854 çıkış tokenı**. Tam giriş fiyatıyla
**maliyet üst tahmini $0,129543**; bu parti için bütçe $1, önizleme üst hesabı
$0,9675. İlk dışlanan partinin üst tahmini $0,119709; iki partinin toplamı
$0,249252. Bu tutarlar fatura değil, cache indirimi hesaba katılmadan yapılan
üst tahminlerdir. Fiyatlar 7 Aralık 2026'da resmi model belgesinden doğrulandı.

V2 cevapları `OUTPUT/api/v2/` altında ayrı cache/defterde tutulur. Sonraki
ücretsiz cache kontrolünde 100 cevap bulundu, yeni ücretli istek gerekmedi.
Protokol metni, şeması, hash'i, maliyet ve kullanım sonuç JSON'unda bulunur.

## Analiz ve sonraki deneyler

- **GPT v2 ve fine-tune ortalamada çok yakın.** Fark yalnız 0,0042; bu 100
  fotoğraflık ve tek çalıştırmalı ölçüm, bir yöntemin kesin üstünlüğünü göstermez.
  Tür doğruluğu ve katı tam eşleşmede fine-tune daha iyi. GPT ise yaka, kol,
  kumaş görünümü, pile ve baskı/süslemede bu altkümede önde.
- **Fine-tuning bütün alanları iyileştirmiyor.** Genel ortalamada frozen'ı
  geçiyor; ancak frozen renk noktası RGB hatasında ve bel tipinde daha iyi.
  Klasik yaklaşım paça tipinde hâlâ en yüksek macro-F1'e sahip.
- **Küçük sınıf desteği görünür tutulmalı.** Kapüşon/bel/pile için 24–25 örnek
  var. Kumaşta 74 smooth, 20 knitted, 4 ribbed, 1 fleece_fuzzy, 1 belirsiz
  referans bulunuyor; diğer kumaş sınıfları için bu altküme kanıt sağlamıyor.
  Sıfır destekli sınıflar tam JSON metriklerinde ayrıca korunur.
- **Hedef ve kategori sınırları validation üzerinde incelenmeli.** Kişi üzeri
  görseller çoğunlukta; hedef kıyafet ve sweatshirt/sweater, sweatpants/trousers
  ayrımları için net tanımlar gerekir. Bütün yaklaşımlar aynı tam fotoğrafı
  gördü; API'ye ürün metni, doğru tür veya referans koordinatları verilmedi.
- **Metodolojik kayıt:** V2, gözlenmiş test sorunu sonrasında aynı fotoğraflarda
  yapılan tanısal tekrardır; yeni bağımsız doğrulayıcı test gibi sunulmamalı.
  Kullanıcının isteğiyle ilk API skorları ana analizden çıkarıldı; bu durum
  protokol değişikliğinin kaydını ortadan kaldırmaz. Yeni prompt/ayar seçimi
  sonraki deneylerde validation kümesinde yapılmalı.
- **6k/9k karşılaştırması aynı kimliklerle sürmeli.** Test/validation setleri
  değişmez. Zero-shot API eğitim büyüklüğüne göre yeniden eğitilmez; mevcut
  v2 cevapları tekrar ödeme yapılmadan aynı 100'lük karşılaştırmada kullanılır.

## Dosyalar

- `results.json`: 300'lük testler, aynı 100'de dört yaklaşım, sınıf destekleri,
  confusion matrisleri, v2 protokolü ve maliyet kaydı.
- Fotoğraf bazındaki tahminler ve kimlik listeleri public repoya eklenmez;
  kullanıcının Drive dosyalarında ve yerel çalışma klasöründe korunur.
- `comparison.csv`: kısa karşılaştırma tablosu.

Orijinal Drive dosyaları, tekil karşılaştırma tahminleri ve API defterleri `runs/evaluation_20261207/`
altında korunur; anahtarlar rapora veya Git'e eklenmez.
Fiyat kaynağı: [OpenAI model belgesi](https://developers.openai.com/api/docs/models/gpt-5.4-mini).
