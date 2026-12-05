# Pipeline Geri Bildirimi ve Maliyet Optimizasyonu (`balanced600_v1` -> `v2`)

Bu belge `balanced600_v1` turunun bulgularına dayanarak prompt, çıktı şeması, veri seçimi, doğrulama kontrolleri ve **token maliyeti** için uygulanabilir önerileri içerir. Bu inceleme kapsamında kod/script değiştirilmemiş ve ücretli deney başlatılmamıştır.

---

## 1. Token Maliyeti Analizi ve Düşürme Önerileri (En Yüksek Etki)

`cost.json` verisine göre 600 ürünlük turun gerçek maliyet dağılımı:

| Kalem | Token | Ortalama / Ürün | Maliyet (USD) | Pay |
| --- | ---: | ---: | ---: | ---: |
| Uncached input | 442.778 | 738 | \$0,1660 | %4,3 |
| Cached input (%79,0 hit) | 1.667.072 | 2.778 | \$0,0625 | %1,6 |
| **Reasoning output** | **1.435.853** | **2.393** | **\$3,2307** | **%84,1** |
| Visible JSON output | 169.059 | 282 | \$0,3804 | %9,9 |
| **Toplam** | **3.714.762** | **6.191** | **\$3,8396** | **%100** |

- **Ana sorun:** Maliyetin **%84,1'i** (`\$3,23 / \$3,84`) yalnızca `reasoning: {"effort": "medium"}` ayarının ürettiği ortalama **2.393 gizli akıl yürütme token'ından** geliyor. Girdi maliyeti (görüntü + prompt) toplamın yalnızca **%5,9'u**.
- Üstelik 151 ürün (%25,2) tek bir `pattern` çelişkisi yüzünden reddedildiği için **kabul edilen ürün başına efektif maliyet \$0,00855** oldu (9.800 kabul edilen ürün için ~\$83,80).

### Maliyeti Düşürmek İçin Somut Adımlar

1. **`reasoning.effort` ayarını `"low"` (veya `"none"` / `"minimal"`) yapın:**
   - Bu sınıflandırma + kaba kutu görevi için ürün başına 2.400 reasoning token'ı gereksiz. `"low"` düzeyi reasoning token'larını ~%70–80 düşürür → aynı modelle (`gpt-5.4-mini` Batch) maliyet **~4× azalır** (600 ürün ~\$1,00–\$1,20; 9.800 ürün ~\$16–\$20).
2. **İki aşamalı (ucuz filtre + etiketleme) akış:**
   - Aşama 1: Ucuz/hızlı bir sınıflandırıcı veya basit heuristik ile yakın çekim / katlı / kullanılamaz fotoğrafları ele (boşa API maliyeti harcanmaz).
   - Aşama 2: Yalnızca geçerli fotoğrafları etiketle.
3. **Alternatif Model / Sağlayıcı Önerileri (ücretli deney başlatılmadı):**
   - **OpenAI:** `gpt-5.4-mini` Batch + `reasoning.effort: "low"` (veya `gpt-4.1-mini` / `gpt-5-nano` Batch — reasoning maliyeti sıfır/çok düşük; önce 50 ürünlük ücretsiz/küçük bir karşılaştırma setinde kalite doğrulanmalı).
   - **Google Gemini Batch API:** `gemini-2.5-flash` (thinking kapalı / `thinking_budget=0`) veya `gemini-2.5-flash-lite` — Batch API %50 indirimli, görsel + bbox konusunda güçlü ve thinking kapatıldığında çıktı maliyeti çok düşük (9.800 ürün için tahmini **\$5–\$12** bandı).
   - **Anthropic Batch API:** `claude-haiku-4-5` Batch (yüksek JSON uyumu, ancak output birim fiyatı Gemini Flash'tan yüksek).
   - **Açık ağırlıklı VLM (Qwen2.5-VL-7B / 72B veya InternVL):** 9.800 ürün tek bir kiralık GPU'da (RunPod/Colab Pro) birkaç saatte sabit ~\$5–\$10 maliyetle çalıştırılabilir; ancak kutu/şema doğruluğu için 50 ürünlük pilot karşılaştırma şart.

---

## 2. Prompt (`instructions.txt`) İyileştirmeleri

1. **`pattern` vs `fit` kuralını açıkça ayırın:**
   - Mevcut prompt *"Copy scraped_fit exactly; if it is unknown, fit must remain unknown."* diyor ve hemen ardından genel kurallara geçiyor. Model bunu `pattern` için de uygulayıp 464/600 üründe `pattern = "unknown"` verdi.
   - **Öneri:** Açıkça ekleyin: *"ONLY `fit` and `material_composition` are copied from metadata. `pattern` is ALWAYS judged visually from the photo; if the garment is plain/single-color, output `pattern: "solid"` even when `scraped_pattern` is `unknown`."*
2. **İki dilli tekrarı kaldırın:**
   - `instructions.txt` şu an 48 satır İngilizce + 60 satır Türkçe (`docs/data_labeling.md` tablosu) içeriyor. Tek, kısa ve net bir İngilizce kural seti hem prompt karmaşasını hem token sayısını azaltır.
3. **Polo yaka & `garment_type` kuralını İngilizce blokta öne çıkarın:**
   - *"A polo collar or button placket on a knit/jersey top does NOT make a `tshirt` a `shirt`."*
4. **`hood` kuralını netleştirin:**
   - Üst giyimde `hood` **asla** `not_applicable` olmaz (yalnızca `trousers`/`sweatpants` için `not_applicable`).
   - Ön görünümde düz bisiklet/V yaka tişört ve gömleklerde `absent` mı `not_visible` mı istendiği ekipçe karara bağlanıp prompta tek biçimde yazılmalı.
5. **Renk noktası ve kutu sınırı uyarısı:**
   - *"Never place a color point on background gaps between legs, inner layers (e.g., white t-shirt/bra under an open hoodie), or skin."*

---

## 3. Çıktı Şeması (`schema.json`) İyileştirmeleri

1. **Özelliğe özel `regions` şeması (discriminated union / `oneOf` veya özellik bazlı alanlar):**
   - Şu an `regions[].labels` tüm 10 özelliğin birleşik enum'u (`56` değer). Bu yüzden model `pattern` bölgesine `floral` / `geometric` (aslında `decoration` değerleri) veya `waist_closure` bölgesine `present` yazabildi.
   - **Öneri:** `regions` dizisini özellik bazlı nesnelere ayırın (örn. `pattern_regions`, `decoration_regions`, ...) veya `anyOf` ile her `feature` için yalnızca kendi geçerli (somut, `unknown`/`none`/`sleeveless` hariç) enum'una izin verin. Böylece şema düzeyinde **0 geçersiz bölge etiketi** garanti edilir.
2. **Global ve bölge tutarlılığını şemayla destekleyin:**
   - `pattern`, `fabric_appearance` gibi tek-etiketli bölge özelliklerinde bölge objesinde `labels` alanını tekrar istemek yerine yalnızca `bbox` isteyip etiketi global değerden devralmak, 143/151 hatayı yapısal olarak ortadan kaldırır.

---

## 4. Veri Seçimi (`balanced_batch.py`) İyileştirmeleri

1. **Yakın çekim / katlı fotoğraf filtresi:**
   - LCW galerilerinden seçilen 17 fotoğraf yakın çekim (yalnızca yaka/bel/doku) veya katlı yığın çıktı. Seçim aşamasında:
     - Mümkünse ürün galerisindeki tam boy (`full-body` / `product_only`) ilk 1–2 kareden seçim yapın; detay kareleri (genellikle galerinin son sıraları) hariç tutun.
     - Kişi üzerinde fotoğraflarda gövde/bacak görünürlüğünü kontrol eden basit bir ön-eleme (veya ucuz VLM triage) ekleyin.
2. **Kaynak `scraped_type` temizliği:**
   - Başlığında "süveter", "hırka", "tunik", "kapüşonlu gömlek" veya URL'sinde farklı kategori geçen ürünler (örn. `lcw_w6jg63z8_29f6b9367d`, `mango_37046354_267ba2522d`) seçim öncesi işaretlenmeli.

---

## 5. Otomatik Doğrulayıcı (`openai_batch.py` / `review.py`) İyileştirmeleri

1. **Üst giyimde `hood = not_applicable` ve `decoration = ["not_applicable"]` reddedilmeli:**
   - Şu an yalnızca alt giyimde üst-giyim alanlarının `not_applicable` olması kontrol ediliyor; üst giyimde `hood`, `decoration`, `pattern`, `fabric_appearance` için `not_applicable` yasaklanmalı.
2. **Renk noktası arka plan kontrolü:**
   - `sample_rgb` ile örneklenen RGB değeri `(>242, >242, >242)` olup `scraped_colors` içinde beyaz/ekru/krem/bej yoksa otomatik `review_queue.csv` içine `suspicious_background_color_point` olarak düşürülmeli.
3. **Kısmi kurtarma / ayrıntılı hata kodu:**
   - Tek bir alanda hata olduğunda (ör. `pattern` çelişkisi) tüm 15 özelliği kaybetmek yerine, hatalı alan `unknown` + `needs_review` olarak işaretlenip `review_queue.csv`'ye yazılabilir (sessiz düzeltme yapmadan, açık `validator_flag` ile).
