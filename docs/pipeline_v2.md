# Kırpma v2

Eski seçim kodu, eşofman altı olasılığı 0,85 iken yalnız sweatshirt kutusu
bulunduğunda onu seçebiliyor. Düşük tür olasılığı kutuyu elemek yerine puanını
azaltıyor. Birleşik sorguların karışık etiket üretmesi de aynı riski artırıyor
([Grounding DINO tartışması](https://huggingface.co/IDEA-Research/grounding-dino-tiny/discussions/6)).

Yalnız padding artırmak hedef seçimini düzeltmez. Segmentasyon yeni model ve maliyet
gerektirir. Bu sürüm mevcut dedektör ve tür modelini kullanır:

- En olası üst/alt grubunun toplam olasılığı ≥0,70 ve en olası tür ≥0,35 olmalı.
- Bu gruptaki en olası iki tür ayrı sorgulanır; bir alternatifin olasılığı en
  olası türün en az %20'si olmalıdır. Sorgu kimliği her kutuda saklanır.
- Karışık/uyuşmayan grup etiketleri, düşük güven ve küçük/dar kutular elenir.
- Aday kırpımlar mevcut 8K tür modeliyle kontrol edilir; aynı gruba ≥0,70
  olasılık vermeyen kutular reddedilir. Bu bağımsız doğruluk kanıtı değildir.
- Kenar payı %15; farklı konumlu benzer puanlı adaylarda tam görüntüye dönülür.

Eşikler başlangıç tercihidir; test hatalarıyla optimize edilmedi. Gerçek tür,
renk, sunum, ürün metni ve elle çizilmiş kutu yönlendirmede kullanılmaz.
İlk tür modeli yüksek güvenle yanılıyorsa bu kontroller yeterli olmayabilir.

## Uygulama ve kontrol

`pipeline_v2.py` eski pipeline/resume modüllerini değiştirmeden yeni yönlendirmeyi
bağlar. Ayrı cache/protokol/Drive çıktısı kullanır; eski checkpoint'ten ağırlık
devralmaz. Aynı v2 koşusu piksel manifestiyle devam eder. Kod ve veri checkout'ları
ayrıdır: kaynak 8K verisi sabit `d700aea2` sürümünde tutulur.

- [x] Yanlış grup, birleşik etiket, doğrulama uyuşmazlığı ve belirsizlik regresyonları.
- [x] Ayrı sorgular, aday doğrulaması ve protokol koruması.
- [x] V2 Colab notebook'u; önce doğrulama önizlemesi, final test varsayılan kapalı.
- [x] Sınırlı GPU inference ve eski pipeline/resume kontrolleri.

Başarı tüm doğrulama fotoğraflarında özellik F1 ve RGB hatasıyla ölçülür;
kırpım oranı tek başına başarı değildir. Test daha önce incelendiği için yeni
sonuçlar geliştirme sonrası karşılaştırmadır; dokunulmamış final test iddiası yapılmaz.

Kontrol: 20 pipeline/resume/v2 testi geçti. Gerçek Grounding DINO tek fotoğrafta
GPU inference ile çalıştı. Doğrulayıcı yalnız rastgele ağırlıklarla API/şekil
kontrolünden geçti; kaynak eğitilmiş checkpoint ile doğruluk ölçülmedi.
