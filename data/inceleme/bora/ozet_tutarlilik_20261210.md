# Ömer `[1200:]` Etiket Tutarlılık İncelemesi (2026-12-10)

- **Kapsam:** Yalnızca `data/etiketli/omer/selection.csv[1200:]` (1.794 etiketli fotoğraf) tarandı; ilk 1.200 kayda dokunulmadı.
- **Görsel kontrol:** Programatik tutarlılık taramasıyla öne çıkan 86 fotoğraf görsel olarak açılıp incelendi; 37 fotoğrafta 37 kesin hata düzeltildi.
- **Düğmeli gömlek yakası (`neckline_shape`):** `shirt_collar` + `v` kombinasyonunda açılmış düğme boşluğunun `v` yazıldığı 16 gömlek `other` olarak düzeltildi (`docs/etiketleme_rehberi.png`).
- **Dik / yarım fermuarlı yaka (`neckline_shape`):** Kapalı dik/yarım fermuarlı yakalarda `v` veya `round_crew` yazılan 14 üst `high_neck` olarak düzeltildi.
- **Yakasız üstler (`collar_shape`):** Yakasız Henley/bisiklet yaka 2 üstte hatalı `stand_collar` etiketi `collarless` yapıldı.
- **Örgü kumaş (`fabric_appearance`):** Kazak sınıfında `smooth` bırakılan ve fotoğrafta örgü dokusu belirgin 5 örnek `knitted` olarak güncellendi.
- **Renk ve alt giyim kontrolü:** Şüpheli bulunan `defacto_h8275ax_108676fa3e` görselde doğrulandı (beyaz eşofman, C1 kumaş üzerinde); eşofmanlarda `pleats`/`button_zip` çelişkisi saptanmadı.
- **Belirsiz kalanlar:** İnce dokulu pürüzsüz görünen kazaklar (29 adet), açık/kruvaze gömlek yaka sınır örnekleri (4 adet) ve kısmen açık yarım fermuarlar zorlanmadan mevcut değerinde bırakıldı.
- **Senkronizasyon:** Ortak `labels.csv`, `omer/labels.csv`, `omer/label_studio_predictions.json`, manifest hash'leri ve yalnızca değişen 37 fotoğrafın `review_status.json` parmak izleri eşitlendi; insan doğrulaması iddia edilmedi.
