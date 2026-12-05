# Balanced 600-Product AI Etiketleme Turu İnceleme Bulguları (`balanced600_v1`)

Bu inceleme `data/annotations/submissions/openai/balanced600_v1/` altındaki 600 tahminin (449 otomatik kontrolden geçen, 151 reddedilen) tamamı üzerinde istatistiksel denetim ve hedefli görsel doğrulama yapılarak hazırlanmıştır. Ham teslim dosyalarına dokunulmamış, düzeltilmiş kopyalar bu klasöre yazılmıştır.

## Özet Tablo

| Metrik | Değer |
| --- | ---: |
| Gönderilen ürün | 600 (6 sınıftan 100'er) |
| Otomatik kontrolden geçen | 449 (%74,8) |
| Otomatik kontrolden geçemeyen (`failures.csv`) | 151 (%25,2) |
| Dışlanan kullanılamaz fotoğraf (`excluded_photos.csv`) | 17 |
| `review_changes.csv` kayıt sayısı | 103 |
| Toplam kullanım maliyeti | \$3,8396 (ürün başı \$0,00640) |

---

## 1. Tekrarlayan Hata Örüntüleri (Kategori Bazlı)

### A. `label_error` (Yanlış Özellik Etiketi)

1. **`pattern = unknown` salgını (464 / 600 ürün — geçen 449'un 317'si dahil!)**
   - **Neden:** Kaynak metadatadaki `scraped_pattern` alanı 600 ürünün 487'sinde `unknown`. Model, `fit` için geçerli olan *"metadata unknown ise unknown bırak"* kuralını `pattern` alanına da genellemiş.
   - **Etki:**
     - **142 ürün**, model global `pattern` alanını `unknown` bırakıp aynı anda `pattern` bölgesi (`solid`: 102, `patterned_other`: 14, `striped`: 13, `heathered`: 5, `geometric`: 4, `floral`: 3, `polka_dot`: 2) çizdiği için `Regional labels conflict with global attribute.` hatasıyla **reddedildi** (tüm 151 hatanın **%94,0'ı**!).
     - **317 ürün** ise model `pattern` bölgesi çizmediği için otomatik kontrolden **geçti**, ancak fotoğraf açıkça düz/çizgili/desenli olmasına rağmen `pattern = unknown` kaldı.
   - **Somut örnekler:** `mango_37077792_1d2fafddbc` (düz sarı tişört, global `unknown` / bölge `solid`), `mango_37052895_8ac96046ef` (çizgili polo, kaynak bile `striped`, global `unknown` / bölge `striped`), `lcw_w6lc45z8_59cfd9d30c` (leopar tişört, global `unknown` / bölge `patterned_other`).

2. **`decoration` etiketlerinin `pattern` bölgesine yazılması (8 örnek)**
   - **Neden:** `schema.json` içinde `regions[].labels` alanı tüm bölge özelliklerinin birleşik (flat union) enum'unu kullanıyor; şema `pattern` bölgesi için `floral` veya `geometric` seçilmesini engellemiyor.
   - **Somut örnekler:** `mango_47011448_6542425003` (`floral`), `mango_77060622_33a8c0ebf4` (`floral`), `mango_37044800_0494750383` (`floral`), `lcw_w6ji50z8_227554d650` (`geometric`), `lcw_w6m712z8_06649df65e` (`geometric`), `lcw_w5cl83z8_3b13cc7234` (`geometric`), `lcw_w6k801z8_8d83ae90bb` (`geometric`), `lcw_w6v236z8_11f3cdd42c` (`['striped', 'geometric']`).

3. **Üst giyimde `hood = not_applicable` (87 örnek; 71'i kontrolden geçti)**
   - **Neden:** `docs/data_labeling.md` kuralına göre `hood` yalnızca alt giyimde (`trousers`, `sweatpants`) `not_applicable` olur; üst giyimde uygulanabilir. Model 61 gömlek, 24 tişört ve 2 kazakta `not_applicable` döndürdü; doğrulayıcı (`openai_batch.py`) yalnızca alt giyimdeki üst-giyim alanlarını kontrol ettiği için 71'i sessizce geçti.
   - **Düzeltme:** Geçen 71 üst giyim kaydı çalışma kopyasında ön görünümde `not_visible` olarak düzeltildi.

4. **Ön görünümde `hood = absent` (156 örnek; 129'u kontrolden geçti)**
   - **Neden:** `instructions.txt` açıkça *"Do not infer absent from front view alone."* dese de model ön fotoğraflarda kapüşon görmeyince sıkça `absent` veriyor. Bu kayıtlar şimdilik `needs_review` olarak bırakıldı; gelecek turda kural ve doğrulayıcı uyumlu hale getirilmeli.

5. **Polo yakalı tişörtlerin `shirt` olarak sınıflandırılması (9 örnek)**
   - **Neden:** `docs/data_labeling.md` açıkça *"Polo veya düğmeli yaka, tek başına tişörtü gömlek yapmaz."* der. Buna rağmen model 9 polo yakalı tişörtü `shirt` etiketledi.
   - **Somut örnekler (düzeltildi):** `lcw_w5j113z8_2351bd8afa`, `lcw_w4ku62z8_06cc1d1a4b`, `mango_37067771_802d86cd90`, `mango_37057790_12bb241a79`, `lcw_s6k471z8_219da42362`, `lcw_w5ku18z8_102e8d47c9`, `lcw_w6ae19z8_140c273e46`, `lcw_s7tq12z8_0380686947`, `lcw_s6gd76z8_40abc44a30`.

6. **Üst giyimde `waist_closure` kullanımı (4 reddedilen örnek)**
   - **Neden:** Gömlek düğme patını veya sweatshirt ön fermuarını `waist_closure = ["button_zip"]` olarak etiketledi.
   - **Somut örnekler:** `lcw_w6kd51z8_283b9d242b`, `lcw_w6gm48z8_37346186bc`, `lcw_w6gd65z8_4af8be8b57`, `lcw_s6y899z8_0279dbd148` (`unknown`).

---

### B. `region_error` (Yanlış Bölge Koordinatı veya Renk Noktası)

Kontrolden geçen ve geçmeyen örneklerde ciddi koordinat kaymaları tespit edildi:
- **İç katman / ten / arka plan üzerine düşen renk noktaları:**
  - `lcw_w6di00z8_a8a888c019` *(geçti)*: Hedef siyah fermuarlı sweatshirt iken `FA:smooth` ve `color_1` beyaz iç spor sütyenine (`RGB 246,246,246`) konmuş.
  - `lcw_w6lj16z8_0485637776` *(geçti)*: Antrasit pantolonda `color_1` bacaklar arasındaki beyaz boşluğa (`RGB 248,246,247`) düşmüş.
  - `lcw_w6t092z8_0272d89aa5` *(reddedildi)*: Mürdüm pantolonda `color_1` bacaklar arasındaki beyaz boşlukta (`RGB 255,252,255`).
  - `lcw_s6k332z8_0d8e43a577` *(reddedildi)*: Bej eşofmanda `color_2` sağdaki beyaz arka planda (`RGB 246,246,246`).
  - `lcw_s6gd76z8_40abc44a30` *(geçti)*: `color_2` modelin alnında; `CL:polo_collar` kutusu modelin tüm kafasını kapsıyor.
- **Yüz/saç/boşluk üzerine çizilen özellik kutuları:**
  - `mango_87090614_a91ddce57f`: `DC:logo` kutusu sweatshirt'ün altındaki boş beyaz arka planda.
  - `lcw_w6ji50z8_227554d650`: `PT:geometric` kutusu modelin yüzü ve saçında.
  - `lcw_w6gd65z8_4af8be8b57`: `HD:present` kutusu kapüşon yerine modelin başında.
  - `lcw_w6m712z8_06649df65e`: `CL:mock_neck` / `NK:high_neck` kutusu modelin gözünde.

---

### C. `unusable_image` (Kullanılamayan / Yetersiz Fotoğraf — 17 Örnek Dışlandı)

LCW galerilerinden rastgele/otomatik seçilen detay ve yakın çekim fotoğrafları hedef kıyafetin temel özelliklerini göstermiyor (`excluded_photos.csv`):
- **Katlı ürün yığını (tek kıyafet yok):** `lcw_w6fk59z8_073b68360b`.
- **Aşırı yakın doku / kenar çekimi:** `lcw_w5aa21z8_45874cee33`, `lcw_w5i800z8_33842407b4`, `lcw_w6ko52z8_9c8d101856`.
- **Yalnızca yaka/göğüs yakın çekimi (kollar ve gövde kesik):** `lcw_w6kg07z8_4e028c7734`, `lcw_w6eo32z8_9042418b7a`, `lcw_w6m712z8_06649df65e`, `lcw_w6iu39z8_0757b90bed`, `lcw_w6kd51z8_283b9d242b`, `lcw_w6fy84z8_2eb2b88b56`.
- **Yalnızca bel/cep yakın çekimi (paça ve pantolon boyu yok):** `lcw_w6kq26z8_70ff73e991`, `lcw_w6jd71z8_1d7a63a692`, `lcw_w5hc39z8_288b662553`, `lcw_w6io45z8_1e55a4d52f`, `lcw_w5ip53z8_0ccefefb55`, `lcw_w6ko62z8_1fdfd55c9c`, `lcw_w63387z8_13926b2173`.

---

### D. `source_data_error` (Yanlış Kaynak Bilgisi)

- `lcw_w6jg63z8_29f6b9367d`: Ürün adı *"Gömlek Detaylı Triko Süveter"*, kaynak `scraped_type = shirt` olarak çekilmiş; oysa ürün gömlek üzerine giyilen triko süveter/kazak. Modelin `sweater` tahmini doğru.
- `mango_37046354_267ba2522d`: URL'si `kadin/pijamalar/triko-urunler` altında olsa da ürün triko kazak.
- Birçok Mango ürünü `kadin/kazaklar-ve-hırkalar` kategorisi altında olmasına rağmen başlığında "tişört" veya "gömlek" geçtiği için `tshirt`/`shirt` olarak çekilmiş (örn. `mango_27037165_6d3619061b`, `mango_37034110_3f1f75b183`).

---

### E. `validator_error` (Model Makul / Kod Kontrolü Reddetti veya Eksik Kaldı)

- **Aşırı katı reddetme (142 ürünün tamamı tek hata yüzünden kaybedildi):** Modelin diğer 14 özelliği ve koordinatları makul olsa bile, yalnızca `pattern` global=`unknown` / bölge=`solid` çelişkisi yüzünden tüm yanıt çöpe atıldı.
- **Ters yönde eksik kontrol (false negative):**
  - `hood = not_applicable` üst giyimde yakalanmadı (71 ürün geçti).
  - `color_points` arka plan/beyaz piksel kontrolü yok (RGB > 245 beyaz noktalar geçti).
  - `decoration = ["not_applicable"]` (`lcw_w6dt01z8_0520e0f06e`) gibi anlamsız kombinasyonlar engellenmedi.

---

### F. `needs_human_decision` (Yeterli Kanıt Yok / Sınırda Durumlar)

- `lcw_w6u071z8_4c55136e84`: *"Fermuarlı Kapüşonlu Erkek Gömlek"* — kapüşonlu fermuarlı gömlek/ceket hibriti (`shirt` vs `sweatshirt`).
- `lcw_w6cg51z8_72416ca491`, `mango_37065996_369c7fe4a7`: Eşofman altı ile jogger pantolon arasındaki sınırda örnekler.
- `lcw_w6hi60z8_0f8dcd16b8`: Altında çizgili gömlek eteği dikili düz kahverengi sweatshirt tunik (`solid` vs `striped`).
- Ön görünümde `hood = absent` işaretlenen 156 üst giyim ürünü (rehberde ön görünümden `absent` çıkarımı yasak, ancak düz bisiklet yaka tişörtlerde pratik kural netleştirilmeli).
