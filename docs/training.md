# Dört yaklaşımın Colab deneyleri

Karşılaşılan sorunlar, kök nedenleri ve önlemleri: [eğitim sorunları kaydı](training_issues.md).

## Hocanın geri bildirimi — final rapor ve sunum

8 Aralık'ta paylaşılan geri bildirim için iki açık teslim koşulu:

- Final raporda farklı hiperparametrelerin performansa etkisi analiz edilecek.
  Classical alpha karşılaştırması mevcut; ResNet için kontrollü karşılaştırmalar
  henüz tamamlanmış sayılmaz. Veri/split/seed sabitken seçilen LR, weight decay veya
  fine-tune kapsamı gibi ayarlar doğrulama kümesinde karşılaştırılacak; süre ve kaynak
  maliyeti de raporlanacak. Epoch eğrisi veya yalnız 3K–5K karşılaştırması bunun yerine geçmez.
  Final test sonuçlarıyla yeniden ayar seçilmeyecek.
- Sunumda Ömer, Bora ve Emir'in katkıları ayrı ve somut açıklanacak. Veri toplama,
  etiketleme/inceleme, modelleme, analiz ve sunum işleri gerçek commit/dosya/inceleme
  kayıtlarıyla ilişkilendirilecek. Görev ataması yapılmış işi kanıtlamaz; AI yardımıyla
  üretilen etiketler insan tarafından tek tek doğrulanmış gibi sunulmayacak.

Bu gereksinimler not edildi; yeni 1.800 seçim turunda eğitim veya tarama başlatılmadı.

## 8K akışı — 10 Aralık

`notebooks/Training_Colab_8K.ipynb` yeni `experiments_8k_v1` Drive klasörünü ve
`8k_reviewed_v1` tag'ini kullanır. Eski 5K notebook'u veri/kod arşivi `6a1780f3`
sürümüne sabitlendi; 3K arşivi korunur. 8K adı yaklaşık eğitim havuzunu ifade eder;
gerçek sayı split ve ürün ailesi kontrollerinden sonra notebook'ta kaydedilir.
Mevcut 3K/5K split dosyası zorunludur; aynı 300 doğrulama ve 300 test korunur.
Yeni akış eski ağırlıkları kopyalamaz; kendi tamamlanmış koşusunu tekrar kullanır,
kesilmiş koşuda sonraki epoch'u açıkça yazdırarak devam eder.
Kesilmiş neural koşunun GPU/precision/micro-batch'i değişmişse özellik çıkarımı veya
eğitim başlamadan durur. Aynı donanımla devam edilir ya da yeni TAG ile ayrı koşu
başlatılır; donanım kanıtları ezilmez. Tamamlanmış model yeniden eğitilmez.

Ana modellerin parametreleri önceki deneylerle aynıdır. Ek doğrulama deneyleri:

| Yöntem | Değişen parametre | Referans | Aday |
|---|---|---|---|
| Frozen ResNet-50 | head learning rate | 1e-3 | 3e-4 |
| Frozen ResNet-50 | weight decay | 1e-4 | 1e-3 |
| Fine-tuned ResNet-50 | encoder learning rate | 1e-5 | 3e-5 |

Her kıyasta yalnız bu parametre değişir. Veri, split, seed=423, model, 25 epoch
üst sınırı ve patience=5 sabittir. Donanım/precision/micro-batch eşleşmesi kontrol
edilir; sonuçlar validation macro-F1, fark, süre, epoch ve VRAM ile Drive'daki
`hyperparameters/` klasörüne yazılır. İki frozen koşu ortak özellik cache'ini kullanır;
bir ek fine-tune koşusu GPU süresini artırır. `RUN_HP_STUDY` bunu açıkça kontrol eder.
Referans süre/VRAM ilk cache dolumunu içerebilir; adaylar sıcak cache kullanır.
`timing_context` bunu belirtir; bu sürelerden saf LR hız etkisi çıkarılmaz.
Classical alpha kıyası da mevcut `classical_trials.json` içinde korunur.

10 Aralık'ta paylaşılan 8K notebook çıktıları bu üç deneyin seed=423 ile çalıştığını
gösteriyor. Ancak frozen referans/aday başlangıçları cache durumundan etkilenebilir;
bu iki kıyas tam kontrollü parametre etkisi olarak sunulmamalı
([açık yöntem sorunu](training_issues.md)). Fine-tune encoder LR=3e-5 doğrulama
macro-F1'i 0.644045'ten 0.676854'e yükseltti. İlk seed ön bulgudur;
final raporda ek seed'lerle tekrarlama ve varyasyon gerekir. HP adayları
testte değerlendirilmez. Ana modellerin sabit test analizi ve 3K/5K/8K veri büyümesi
kıyası önceden belirlenen varsayılan ayarlarla yapılır; testle ayar seçilmez.

T4 için FP16, L4/A100 için yerel destek varsa BF16 seçilir. BF16 emülasyonu T4'te
yerel destek sayılmaz ([PyTorch](https://docs.pytorch.org/docs/stable/generated/torch.cuda.is_bf16_supported.html)).
Bu düzeltme algoritma imzasını değiştirir; eski ağırlıklara uyumluymuş gibi hash
eşlemesi eklenmedi. 5K arşivi eski koduyla açılır. Veri büyümesi analizinde eski
koşuların GPU/precision farkları da sınırlama olarak belirtilmelidir.

GPT yalnız eski `experiments_v1/api/v2` cache'inden okunur; eksikse atlanır.
Yeni API isteği veya key girişi yoktur. Ana test 300 fotoğrafta, dört yaklaşım
kıyası aynı önbellekli 100 fotoğrafta yapılır. Sınıf/özellik F1, destek, kaynak ve
sunum alt grupları, RGB hatası, karışıklık ve örnek hata galerileri korunur.

### Sunum için katkı kanıtları

| Kişi | Kayıtlı iş | Kanıt |
|---|---|---|
| Ömer | Repo/eğitim akışı geliştirmeleri; kendi AI destekli etiketleme teslimleri; Emir çapraz incelemeleri | Git geçmişi, `data/inceleme/omer/`, `data/etiketli/omer/ai_labels_*.csv` |
| Bora | Kendi AI destekli etiketleme teslimleri; Ömer çapraz incelemeleri | `b966b44b6`, `data/inceleme/bora/ozet_tur20261209.md` |
| Emir | Kendi AI destekli etiketleme teslimleri; Bora çapraz incelemeleri | `10f9b634f`, `data/inceleme/emir/ozet_tur20261209.md` |

Bunlar dosya/commit kanıtlarıdır; kişilerin insan olarak yaptığı tasarım, kontrol,
analiz ve sunum katkıları ekipçe ayrıca netleştirilmeli. Görev verilmiş olması veya
AI çıktısı, insanın tüm fotoğrafları tek tek doğruladığı anlamına gelmez.

## 3K ve 5K deney arşivleri

- `notebooks/Training_Colab_3K.ipynb`: 3K veri/kod sürümü `2dbe107a` ve eski
  `experiments_v1` klasörü. Eğitim kodu rapordaki `9c0b2d55` ile aynıdır; GPT v2 düzeltmesi vardır.
- `notebooks/Training_Colab_5K.ipynb`: `experiments_5k_v1`, `TAG=5k_reviewed_v1`.
  Eski Drive split dosyası kopyalanır; aynı 300 doğrulama ve 300 test kimliği korunur.
  Eski split yoksa yeni değerlendirme seçmek yerine işlem durur.
- 5K bir deney adıdır: 5.392 etiketli fotoğraf eksi 600 değerlendirme, en fazla
  4.792 eğitim ürünü. `--train-size all` kopya/akrabalık kontrolünden sonra eğitim
  havuzunun tamamını alır. Gerçek sayı, kaynak/tür dağılımı ve maskelenen alanlar kaydedilir.
- Dört yöntem ve eğitim parametreleri aynıdır. Üç yerel model yeniden eğitilir;
  GPT eğitilmez ve **tekrar çağrılmaz**. `--api-cache-output` eski v2 ledger'ını
  okurken yeni metrikleri 5K çıktısına yazar; eski skorları ve harcama kaydını ezmez.
  Cache eksikse notebook yeni API isteği göndermeden GPT karşılaştırmasını atlar.
- 8 Aralık teslimiyle 5.392 fotoğrafın tamamının ekip AI inceleme fingerprint'i geçerlidir.
  Ham `needs_review` kökeni insan onayı gibi değiştirilmez.

Uygulama: ayrı notebook ve çıktı klasörleri; bütün eğitim havuzu desteği; paylaşılan
GPT v2 cache ile yeni skorları ayırma; aynı fotoğraf kümesini zorunlu tutan analiz;
sınırlı sentetik kontroller. Yerelde eğitim veya API çalıştırılmaz.

## 5K hata analizi

Colab ortamı değişip henüz model/checkpoint üretilmemiş bir koşunun `run.json`
kaydı farklı kalırsa başlangıç metadata'sı yenilenir; eski ayarlar
`run_config_history.json` içinde korunur. Öğrenilmiş veya tanınmayan bir dosya varsa
otomatik yenileme yapılmaz: hata hangi veri/kod/paket/ayar alanlarının değiştiğini
gösterir ve ayrı TAG ister. Checkpoint güvenlik kontrolü kaldırılmaz.

Eğitim kodu imzası veri işleme, model ve metrik modüllerini kapsar; CLI kayıt/log
yardımcıları algoritma imzasına dahil değildir. `0fb52f2f` ve `f1f1b565` sürümlerinin
eğitim modülleri bire bir karşılaştırılarak aynı bulunmuştur. Yalnız bu iki eski tam
imzadan doğrulanmış algoritma imzasına geçiş, diğer tüm koşu ayarları aynıysa kabul
edilir ve geçmişe kaydedilir. Model/checkpoint yeniden yazılmaz. Bilinmeyen imza,
değişmiş algoritma, veri, paket veya parametre farkı otomatik kabul edilmez.

`src/training/experiment_analysis.py` yalnız kayıtlı tahminleri ve referansları okur.
Her karşılaştırmada bütün yöntemlerin fotoğraf kimlikleri bire bir aynı olmalıdır.
Notebook önce üç yerel modeli tam 300 testte, sonra dört yaklaşımı mevcut GPT
cevaplarının ortak alt kümesinde (varsayılan 100) ayrı ayrı karşılaştırır.

`analysis_TAG/` altında özellik bazında accuracy/macro/micro F1 ve kapsama,
sınıf bazında precision/recall/F1/destek, karışıklık matrisleri, uygulanabilirlik
başarısı, referans maskeleri, fotoğraf bazında ayrık hatalar ve sıralı renk hataları
CSV/JSON olarak çıkar. Kaynak, kıyafet türü, sunum ve kaynak cinsiyet kategorilerine
göre özellik sonuçları da kaydedilir. Küçük gruplar işaretlenir; destekleri farklı
grupların macro-F1 değerleri kesin neden/üstünlük kanıtı sayılmaz.

Notebook öğrenme eğrileri, özellik F1 ısı haritası, sınıf karışıklıkları, yanlış
tahmin galerileri, RGB hata dağılımı, eğitim süresi ve test VRAM/süre tablolarını
gösterir ve PNG/CSV olarak Drive'a kaydeder. RGB MAE algısal renk uzaklığı değildir.
Unknown/not_visible ve çelişkili referanslar maske olarak kalır, doğru negatif sayılmaz.
Eski 3K tahminleri varsa aynı güncel test referanslarına karşı yeniden skorlanabilir;
bu, eski raporu veya modelleri değiştirmez. Referans/koşul farkları ayrıca belirtilir.

Test yalnız final rapor içindir; test hata örnekleriyle tekrar ayar/prompt seçilmez.
Yerel model GPT-5.4 mini referansını geçerse fark ortak fotoğraflarda raporlanır;
daha güçlü API modeli gelecekte ayrı protokol/bütçe ile eklenebilir. Otomatik çağrı yoktur.

## Tasarım ve uygulama planı

Onaylanan yaklaşımlar: HSV/HOG/LBP + doğrusal SVM (SGD), dondurulmuş ResNet-50,
aynı ResNet-50'nin fine-tune sürümü ve sabit GPT-5.4 mini zero-shot değerlendirmesi.
EfficientNet/DINOv2 alternatifleri ana karşılaştırmaya eklenmedi; aynı encoder
kullanmak fine-tuning etkisini ayırır. Eski Zara pilotu bu deneylere karıştırılmaz.

- [x] Güncel CSV'lerden maskeli hedefler ve kalıcı, gruplu veri bölünmesi.
- [x] Üç yerel yaklaşım, ortak metrikler, GPU profilleri ve devam checkpoint'i.
- [x] Varsayılan kapalı API; ön maliyet hesabı, kalıcı harcama defteri ve cache.
- [x] Colab notebook'u, kısa kullanım ve sınırlı yerel doğrulama.

Her ölçekte eğitim 3.000/6.000/9.000 **ayrı üründür**. İlk deneyde kullanıcının
onayıyla en fazla 5 ürün eksik kabul edilir: 2.995 eğitim + 600 değerlendirme. Doğrulama 300,
test 300 sabit ürün içerir. Mevcut 3.595 fotoğrafın benzer kopyaları elenince yeterli ürün kalmazsa eğitim durur; izin verilen
5 ürün dışında sayıyı sessizce azaltmaz. Türü belirsiz ürünler yalnız eğitimde
diğer geçerli özellikleri için kullanılabilir. Değerlendirmede her türden tam
100 ürün vardır: 50 doğrulama + 50 test.
Aynı ürün kimliği, doğrulanmış aile veya aynı SHA256 için bir temsilci kullanılır;
ek görseller yeni eğitim ürünü sayılmaz. Yakın pHash benzerliği yalnız split'i
birlikte tutar; farklı kimlikli ürünleri otomatik olarak veri dışına çıkarmaz.
İlk değerlendirme kümesi yalnız benzerlik grubu tekil ürünlerden seçilir.
Sonradan değerlendirmedeki bir ürüne benzeyen yeni ürün eğitimden ayrı tutulur.
İlk split dosyası Drive'da saklanır; yeni teslimlerde aynı dosya genişletilir.

Gruplama: kaynak + ürün kimliği, görsel SHA256; pHash uzaklığı <= 2 yalnız aday bulur.
10 Aralık düzeltmesiyle adaylar 64×64 RGB piksel doğrulamasından da geçer:
ortalama mutlak fark <= 3 ve kanal farkı > 12 olan piksellerin oranı <= %1.
Silueti benzer ama farklı renkteki ürünler bu nedenle kopya sayılmaz.
Bilinen farklı kimlikli aynı ürün aileleri için isteğe bağlı
`data/etiketli/group_overrides.csv` (`photo_id,group_id`) kullanılır.
Bu kontroller tüm semantik kopyaların bulunduğunu garanti etmez.
Yeni teslim mevcut değerlendirme gruplarını veya eğitim/değerlendirme gruplarını
birleştiriyorsa kod durur; split değiştirmez. Eğitim içindeki gruplar birleşebilir.

Sıralama gerçek kıyafet türünü dengeler; tür içinde kaynak/cinsiyet/etiketleyici/
sunum oranlarını korumaya çalışır. Tüm özelliklerin dağılımı ayrıca CSV'ye yazılır.
Nadir sınıflar birleştirilmez veya değerlendirmeden gizlenmez.

Girdi yalnızca tam fotoğraftır; etiket koordinatlarıyla kırpma, ürün metni,
URL, kaynak adı, bilinen tür veya materyal bilgisi modele verilmez.
`fit`, fiber içeriği ve mağaza renk adları görsel hedef değildir.
Unknown/not_visible ve çelişen bölgesel etiketler maskelenir.
Not_applicable ayrı applicability hedefidir; eksik değerle birleştirilmez.
Çok etiketli alanlarda geçerli bölgelerin birleşimi kullanılır; belirsiz bölge
varsa alan maskelenir. Renkler sıra/presence maskesiyle öğrenilir.

İki ResNet aynı ImageNet1K_V2 başlangıcını, başlıkları ve 384 letterbox girdiyi
kullanır. Yalnız yatay çevirme uygulanır; renk hedefini bozan jitter kullanılmaz.
Etkin batch 32; T4=8x4 FP16, L4=16x2 BF16, A100=32x1 BF16 başlangıç ayarıdır.
Gerçek VRAM ölçülmeden sığma/süre garantisi yoktur. İsteğe bağlı mikro batch
değişebilir; etkin batch ve model değişmez. Encoder BN istatistikleri sabittir.
Fine-tune: 2 epoch başlık, sonraki 3 epoch layer4, sonra tüm encoder.
AdamW, head LR=1e-3, encoder LR=1e-5, weight decay=1e-4; en çok 25 epoch,
5 epoch sabır. Eğitim sınıf ağırlıkları sqrt(inverse frequency), üst sınır 3.
Çok etiketli alanlarda pozitif ağırlıkları eğitimden hesaplanır ve aynı sınırla kısılır.
En iyi checkpoint yalnız doğrulama macro-F1 ile seçilir; test ayrı komuttur.

Ekibin karşılıklı AI incelemesi tamamlanmış review olarak kabul edilir.
Kullanıcı 6 Aralık 2026'da mevcut etiketli teslimlerin tamamının bu süreçten
geçtiğini onayladı. `data/etiketli/review_status.json`, bu onayı selection/labels
dosyalarının LF-normalize SHA256 değerlerine bağlar. Mevcut 3.595 fotoğraf
varsayılan ayarlarla kullanılabilir; ayrıca insan onayı şartı yoktur.
Sonuçların inceleme türü `team_ai_reviewed` olarak kaydedilir. İnsan doğrulaması
ayrıca mevcutsa `human_verified` olarak ayrılır; ham etiket kökeni değiştirilmez.
20261207 eklerinden sonra önceki 3.595 fotoğrafın incelemesi `photo_fingerprints`
ile fotoğraf SHA-256 ve eğitim hedeflerine bağlanarak korunur. Yeni 597 etiket,
önceki teslimin incelemesini miras almaz; sonraki ekip incelemesini bekler.
Yeni/değişmiş teslimin incelemesi tamamlanınca yalnız incelenen hedeflerin kaydı güncellenir.
İncelemesiz veri yalnız açık `--allow-unreviewed-eval` seçeneğiyle geçici
çalıştırılır; sonuçları `unreviewed_provisional` olur. İlk deneyin sabit veri/commit
kaydı korunur; yeni veriyle çalışırken ayrı deney etiketi kullanılır.

API: sabit `gpt-5.4-mini-2026-03-17`, reasoning=none, 384 tam görüntü,
high detail, strict JSON, en çok 1.024 çıktı tokenı. Varsayılan yalnız maliyet
önizlemesi. Ücretli çalıştırma ayrı `--execute` gerektirir; SDK tekrarları kapalı.
Her istekten önce üst sınır harcama rezerve edilir. Timeout/kesinti sonrası
sonucu bilinmeyen istek otomatik tekrarlanmaz; rezervasyon harcanmış sayılır.
Aynı çalışma klasöründe tek süreç kilidi vardır. Cache; model/prompt/schema/
görsel/ayarlarla anahtarlanır, GT veya eğitim büyüklüğüyle değil.
Sabit test cevapları 3k/6k/9k için yeniden ücret ödenmeden kullanılır.
Defter aynı klasördeki önceki harcamaları da bütçeye dahil eder.
Fiyat varsayımı 6 Aralık 2026: input $0.75/M, output $4.50/M; cache indirimi
hesaba katılmaz. Önizleme muhafazakâr token üst sınırıdır; fatura garantisi
değildir. Fiyat değişirse kodun ücret sabitleri yeniden kontrol edilmelidir.

Kaynaklar: [ResNet-50](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet50.html),
[GPT modeli/fiyat](https://developers.openai.com/api/docs/models/gpt-5.4-mini),
[görsel token hesabı](https://developers.openai.com/api/docs/guides/images-vision).

## Çalıştırma

`notebooks/Training_Colab_8K.ipynb` güncel giriş noktasıdır; 3K ve 5K notebook'ları
arşivdir. Çıktıları Drive'a yazın. İlk hücre mevcut Colab repo klasörünü de
notebook'ta belirtilen sabit commit'e günceller;
yerel takipli dosya değişikliği varsa bunları ezmeden durur.
İlk çalışmanın tam paket sürümleri (CUDA build dahil) Drive'a kilitlenir.
Sonraki runtime aynı Python sürümünü kullanmalı; farklı ortamla yeniden deney
için ilk hücrede ayrı OUTPUT seçilir. Checkpoint kontrolü atlanmaz.
CLI eşdeğeri repo kökünden:

```bash
python -m src.training.experiment prepare --output /path/to/Drive/clothing
python -m src.training.experiment train --output /path/to/Drive/clothing --method classical --train-size 3000
python -m src.training.experiment train --output /path/to/Drive/clothing --method frozen --train-size 3000
python -m src.training.experiment train --output /path/to/Drive/clothing --method finetune --train-size 3000
python -m src.training.experiment test --output /path/to/Drive/clothing --method frozen --train-size 3000
python -m src.training.experiment api --output /path/to/Drive/clothing --split test
```

Son komut ücretsiz önizlemedir. Ücretli örnek: aynı komuta
`--execute --max-usd 1 --limit 20` eklemek en fazla 20 fotoğraflık pilotu açar.
Prompt/maliyet pilotunu `--split validation` ile yapın; son testten önce ayarları dondurun.
Tam karşılaştırmada tüm modeller aynı test fotoğraflarında ölçülür; kısmi API
çalışmasının metrikleri tüm test sonucu gibi sunulmaz.
API anahtarı yalnız `OPENAI_API_KEY` ortam değişkeninden okunur.
Notebook'ta ücretli çalışma varsayılan kapalıdır; Run all API çağrısı yapmaz.

Güncel API protokolü v2'dir. Tüm özellikler birlikte istenir; desen kumaşın
yüzeyi olarak açıklanır ve `pattern=not_applicable` şemadan çıkarılır.
V2 cache ve maliyet defteri `OUTPUT/api/v2/` altındadır; eski protokolün
kayıtları ezilmez. Ana karşılaştırma yalnız düzeltilmiş 100'lük partiyi kullanır.

Varsayılan seed 423; tekrarlar için 466 ve 2026 kullanılabilir. Split seed'i
değiştirilmez. `run.json`, train/validation dağılımları, epoch geçmişi,
checkpoint, ham tahminler ve metrikler çıktı klasöründe saklanır.
Test metrikleri sınıf desteği, macro/micro F1, confusion, applicability,
tüm bilinen alanlarda tam eşleşme, RGB MAE ve kaynak/sunum kırılımını içerir.

## 7 Aralık 2026 — klasik eğitim hız düzeltmesi

**Gözlem:** Kullanıcı Colab L4 oturumunda klasik yaklaşımın yaklaşık 70 dakika
eğitim çıktısı görünmeden sürdüğünü bildirdi ve çalışmayı durdurdu. Bu koşunun
tamamlanması veya başarı metriği doğrulanmadı; final deney sonuçlarına katılmaz.
Önceki 10–30 dakika tahmini ölçüme dayanmıyordu ve bu koşuda tutmadı.

**Eski uygulama:** Her özellik için LinearSVC, en çok 5.000 iterasyon ve üç C
değeriyle tekrar eğitim; aynı RGB Ridge regresyonlarının her C turunda tekrar
çözülmesi. Küçük/seyrek sınıflarda dual SVM, büyük yoğun matrislerde Ridge'in
varsayılan çözücüsü ve fazla BLAS thread'i CPU maliyetini artırabilir.
Özellik çıkarımında cache, sınıflandırıcı bazında checkpoint veya ara ilerleme
yoktu. Notebook alt sürecin çıktısını açıkça hücreye aktarmıyordu.
Colab süreç profili alınmadığı için 70 dakikanın hangi adımda harcandığı kesin
olarak bilinmiyor. L4 bu CPU uygulamasını hızlandırmaz.

**Yeni uygulama:** Aynı HSV/HOG/LBP girdileriyle SGD üzerinden doğrusal SVM,
hinge loss, ortalamalı ağırlıklar, en çok 100 epoch; yalnız doğrulamada
alpha=1e-4/1e-3 seçimi. Bu, eski LinearSVC ağırlıklarıyla birebir eşdeğer bir
eğitim değildir; yöntem ailesi klasik doğrusal SVM olarak kalır.
RGB Ridge LSQR ile en çok 100 iterasyonda çözülür, iki alpha arasında yeniden
kullanılır. Ağır sayısal işlemler iki CPU thread'iyle sınırlandırılır.
Görsel özellikler SHA256 + çıkarıcı sürümüyle cache'lenir; her 500 yeni görselde
kaydedilir. Tamamlanan her çıkış modeli atomik checkpoint'e yazılır.
İlerleme her 100 görselde ve her modelden önce/sonra görünür; notebook çıktıyı
satır satır aktarır. Hücre kesilince alt süreç sonlandırılır.

Yeni notebook `TAG='fast_v2'` kullanır; eski başarısız koşu ayarlarıyla karışmaz.
Sabit 600 değerlendirme fotoğrafı, eğitim verisi ve diğer üç yaklaşım korunur.
Performans kontrolü sentetik 2.995 x 1.982 özellik matrisi üzerinde, iki CPU
thread'iyle yapılır. Bu kontrol Colab uçtan uca süresini veya gerçek veri
başarısını ölçmez. İki alpha denemesi sırasıyla 24,816 ve 31,959 saniye;
toplam 56,795 saniye sürdü. Görsel çıkarımı, Drive I/O ve checkpoint yazımı
bu sentetik çözücü ölçümüne dahil değildir. Colab uçtan uca süresi henüz ölçülmedi.

Kaynak: [SGDClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.SGDClassifier.html),
[Ridge / LSQR](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html).

### Önceki kısa kontroller

Güncel veriyle hazırlık: 2.995 eğitim, 300 doğrulama, 300 test; her türden
50 doğrulama + 50 test. Üç küçük güvenlik testi; sentetik girdide iki ResNet
yolunun ileri/geri adımı, klasik özellik/öngörü ve tek epoch başlık eğitimi /
checkpoint devamı kontrol edildi. Gerçek veriyle tam eğitim yapılmadı.
20 istek için muhafazakâr API üst hesabı $0,1839; API çağrısı yapılmadı.
