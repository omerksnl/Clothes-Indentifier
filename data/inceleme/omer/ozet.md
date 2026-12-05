> Bu rapor ilk 1.800 ürünün kontrolüne aittir. Güncel seçim 3.600 üründür; Ömer’in ek 600 görselinin kapsamı `data/etiketli/omer/new600_summary.json` içindedir.

# Ömer — ortak veri ve son kontrol

Kaynak teslim commit'i: `f040556e`. Kontrol 5 Aralık 2026 tarihinde yapıldı.
Üç teslimdeki etiket değerleri, koordinatlar ve durumlar değiştirilmeden ortak tablo oluşturuldu.
Arkadaşların düzeltmesi gereken bulgular uygulanmadı; ekip promptuna işlendi.

## Doğrulanan kapsam

- 1.800 benzersiz ürün ve seçili fotoğraf; setler arasında ürün ve görüntü SHA-256 çakışması yok.
- 1.798 etiketli fotoğraf ve gerekçeli 2 dışlama; durum hesabı eksiksiz.
- 32.291 etiket satırı; mevcut doğrulayıcıyla değer, geometri ve gerekli özellik kontrolleri çalıştırıldı.
- Fotoğraf dosyalarının SHA-256 değerleri seçim listeleriyle karşılaştırıldı.
- CSV ile teslim anındaki Label Studio genel özellik seçimleri karşılaştırıldı; çoklu etiketler bölge birleşimiyle değerlendirildi.
- Emir'in 600'ünden aşağıdaki 12 fotoğraf doğrudan görsel olarak açılıp incelendi.
  Bu küçük örneklem 600 fotoğrafın veya bütün kutuların doğrulandığı anlamına gelmez.
  Yeni görsel etiket düzeltmesi yapılmadı; belirsiz sınıf/giysi ayrımları kesin hata diye yazılmadı.

## Arkadaşlara devredilen somut bulgular

`bulgular.csv` toplam 35 kayıt içerir; bu sayı hatalı fotoğraf sayısı değildir.

- Bora: Ömer setinde çözümden sonra kalan 9 kuyruk kaydı ve 9 eski kaynak önerisi.
- Bora: Kendi setinde aynı süsleme için CSV/Label Studio uyuşmazlığı ve ona bağlı kaynak önerisi (aynı fotoğraf, iki bulgu).
- Emir: Bora setinde yaptığı 14 kapüşon ve 1 kumaş düzeltmesinin kaynak önerileri eski değerde kalmış.

Bu kayıtlar doğru etiketin eski yardımcı dosyaya uydurulması için değil, yardımcı kayıtların
kanıta göre uzlaştırılması içindir. `bulgular.csv` kontrol anının kaydıdır; sonraki
çözümler ilgili kişinin `degisiklikler_ortak.csv` ve `ozet_ortak.md` dosyalarına yazılır.
Ortak tabloda ilk etiketleyen/model korunur; `reviewer` yalnız değişiklik kaydında
karşılığı olan özelliklere aktarıldı. İnsan doğrulaması veya genel kalite oranı iddiası yoktur.

## Görsel kontrol örneklemi

- `mango_37071495_2bb040a321`
- `mango_17047910_829d98d1b1`
- `mango_37071364_38a556b7a2`
- `mango_37052893_31ab47636a`
- `mango_17062549_cbb6189761`
- `mango_37061403_4e7f71e610`
- `lcw_w6fg54z8_47928d50bb`
- `lcw_w6j834z8_1914497eef`
- `mango_47051379_50f146d856`
- `mango_37009132_28795d9506`
- `lcw_w6fc77z8_61fb4d2a07`
- `lcw_w6ij33z8_363a84207c`
