# Emir — yeni 600

emir: yeni 600 seçim, altı türden 100'er ürün. Bunlar henüz görsel etiket değildir.
Kişinin toplam 1200 ürünü data/etiketli/emir/selection.csv içindedir.
Yalnız bu yeni 600'ü etiketle; önceki 600'ü tekrar teslim etme.
İsteğe bağlı Label Studio için bu notebooku Colab'da aç ve emir_new600.zip yükle.
Yeni Drive çalışma adı önceki 600'ün oturumundan ayrıdır.
Ekip işleyişi ve düzeltmeler: docs/annotation_review_prompt.md.

ZIP yerel dağıtım paketidir ve Git tarafından yok sayılır; repo üzerinden modelle etiketlemek ZIP gerektirmez.

Yerel ZIP yeniden üretme: python -m src.annotation.balanced_batch --name emir --package-existing
