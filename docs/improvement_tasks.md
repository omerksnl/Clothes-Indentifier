# Independent improvement tasks and Colab handoff

Accepted scope: three **separate** fine-tuning ablations against the same completed final B, validation selection macro-F1 **0.686400538**. They extend the fine-tuning part of the proposal; they do not replace its four-method grouping (classical, frozen, fine-tuned, GPT). No combined run is required. Consider combinations only after the individual changes help.

| Task | Notebook | Single change | Default Drive output |
| --- | --- | --- | --- |
| Encoder | `notebooks/Training_Colab_Encoder.ipynb` | ConvNeXtV2 Tiny `fcmae_ft_in1k`, global pooling, 2048 adapter, same heads | `CS423/improvements/encoder_seed423_v1` |
| Attention | `notebooks/Training_Colab_Attention.ipynb` | Original ResNet50 + spatial attention heads/global fusion | `CS423/improvements/attention_seed423_v1` |
| GradNorm | `notebooks/Training_Colab_GradNorm.ipynb` | Original global ResNet50 + adaptive 12 classification-task weights; auxiliary losses fixed | `CS423/improvements/gradnorm_seed423_v1` |

Use one friend and one Colab GPU runtime per task, including the friend using a Mac. Data/artifacts live on MyDrive, not on the laptop. Each notebook freezes its resolved code commit and inputs in its own `execution_lock.json`, with its own active-runtime marker. Repeated execution resumes that task only. Do not run two runtimes against the same output or alter baseline files.

Frozen inputs: data commit `85317e74487cf5c55961223a07f2b39b1c80110d`; reviewed train10169, validation300, test300 references; completed final B `CS423/experiments_final_B_reviewed_v1/final_manifest.json`, its expanded `boxes.json`, and baseline run `finetune_seed423_final_B_reviewed_v1`. The run requires `run.json`, `input_manifest.json`, `photo_ids.json`, `validation_metrics.json`, `validation_predictions.json`, `training_summary.json`; preserve `best.pt` too when available. Baseline weights are never used to initialize training. Original 8K boxes/router outputs are not substitutes for the completed final B inputs. The CLI checks all train/validation crop pixels, IDs, targets and resume signatures. It reconstructs crops from frozen boxes, with no detector/router preparation step.

Same training controls: seed423, ImageNet start, maximum25 epochs, patience5, head LR1e-3, encoder LR3e-5, weight decay1e-4, effective batch32, 384px, threshold0.5. No color jitter (RGB targets), new data, user-selected garment types/manual boxes, held-out test evaluation or paid APIs. L4 preferred; A100 is an option. Automatic micro-batch is 4 for L4/A100 and 1 for other CUDA GPUs; explicit overrides 1/2/4 are allowed. T4 uses FP16; no memory-fit or 75% guarantee. Inspect actual first-step peak memory. Resume requires its existing signature; after OOM, use a fresh output with micro-batch1 if the batch must change.

Run notebook cells in order: mount Drive and set paths; freeze code/data and install Colab dependencies; train; validate; export. The notebooks pin timm1.0.15, transformers4.57.3 and Pillow12.0.0 without replacing Colab Torch/CUDA. Optional GitHub secret travels only in an environment HTTP header. Code checkout: `/content/clothes-improvements-code`; pinned data worktree: `/content/clothes-improvements-data`; frozen crop cache: `/content/shared_frozen_crops`.

CLI interface (the notebook supplies these paths):

```text
python -u -m src.training.improvement_experiments train|validate --variant encoder|attention|gradnorm --baseline-run BASELINE_RUN --manifest FINAL_MANIFEST --root PINNED_DATA_ROOT --boxes FINAL_B_BOXES --output OWN_OUTPUT --crop-cache /content/shared_frozen_crops --micro-batch 2
```

Deliverables per task: full ZIP (best weights/config/history/predictions/input proofs/analysis and attention gallery when available), inventory with hashes, and small results ZIP for the GitHub report. Send an independently accessible Drive link for `best.pt` or the full ZIP, plus small results and inventory. Keep `last.pt` on Drive for resuming. Do not commit weights/caches/full ZIP. No result is claimed until the Colab run and validation finish.

## Copyable prompt: encoder friend

```text
CS423 projesinde yalnızca bağımsız ENCODER deneyini Colab'da çalıştırmanı istiyorum; Mac kullanıyorsan da çalışma Colab GPU'da olacak. Diğer arkadaşların attention/GradNorm deneylerini çalıştırma veya bunlarla birleştirme.

Repo: https://github.com/omerksnl/Clothes-Indentifier
Açılacak notebook: notebooks/Training_Colab_Encoder.ipynb (Colab > GitHub > bu repo > notebook).
Deney: ImageNet başlangıcından ConvNeXtV2 Tiny fcmae_ft_in1k + global pooling + 2048 adapter ve aynı attribute head'leri. Karşılaştırma tamamlanmış final B'nin 0.686400538 validation macro-F1 skoru; önceki 8K B değil.

MyDrive'ında tamamlanmış final B klasörü erişilebilir olmalı: CS423/experiments_final_B_reviewed_v1. Burada final_manifest.json, tamamlanmış 10K boxes.json ve finetune_seed423_final_B_reviewed_v1/ altında run.json, input_manifest.json, photo_ids.json, validation_metrics.json, validation_predictions.json, training_summary.json bulunmalı; best.pt bulunmalı (başlangıç ağırlığı olarak kullanılmaz). Dosyalar farklı Drive yolundaysa yalnızca notebook başındaki BASELINE_ROOT/BASELINE_RUN yollarını düzelt. Dosyaları Mac'e indirmen gerekmez. Eksik input proof/box varsa dur ve bildir; eski 8K dosyaları kullanma veya yeni detector/router çalıştırma.

L4 GPU tercih et; A100 da denenebilir. T4 FP16 micro-batch1/2 kullanır. MICRO_BATCH=None otomatik L4/A100 için4, T4/diğer CUDA için1 seçer; açık1/2/4 override yapılabilir; gerçek ilk-adım VRAM raporunu kontrol et, bellek veya %75 başarı garantisi yok. OOM nedeniyle batch değişecekse mevcut checkpoint'in imzasını bozma, yeni OUTPUT seç ve micro-batch1 dene. Kendi çıktı klasörün CS423/improvements/encoder_seed423_v1. Aynı OUTPUT'u ikinci runtime'da açma. İlk setup code commit'ini ve girdileri kilitler; resume aynı protokolde yapılır.

Hücreleri sırayla çalıştır: Drive mount/paths -> setup -> train -> validate -> export. Notebook data commit85317e74487cf5c55961223a07f2b39b1c80110d ve train10169/validation300/test300 referanslarını sabitler. Seed423, maksimum25 epoch, patience5, effective batch32, headlr1e-3/enclr3e-5/WD1e-4/384px/threshold0.5 aynıdır. Yeni eğitim ImageNet'ten başlar, final B ağırlıklarından devam etmez. Test/API/yeni veri/color jitter/manual type veya box yok; baseline dosyalarını değiştirme. Notebook dışında eğitim kodunu, veriyi, demo ve sunumu değiştirme. Küçük sonuçları ve kısa raporunu yalnız reports/improvement_encoder/ altında commit edip pushla; büyük dosyaları Drive linkiyle paylaş. Özel repo erişimi gerekiyorsa Colab Secrets'ta GITHUB_TOKEN kullan, token'ı URL'ye koyma.

Bittiğinde encoder_small_results.zip, handoff_inventory.csv ve best.pt veya encoder_full_handoff.zip için Ömer'in erişebildiği ayrı Drive linkini gönder. last.pt Drive'da kalsın. GPU/ilk-adım peak VRAM, seçilen epoch, validation macro-F1 ve final B farkını bildir; hata varsa hücre/hata mesajını gönder. Büyük ağırlıkları/full ZIP'i GitHub'a yükleme.
```

## Copyable prompt: attention friend

```text
CS423 projesinde yalnızca bağımsız ATTENTION deneyini Colab GPU'da çalıştırmanı istiyorum; Mac kullanıyorsan da Colab kullan. Encoder veya GradNorm deneyini çalıştırma/birleştirme.

Repo: https://github.com/omerksnl/Clothes-Indentifier
Açılacak notebook: notebooks/Training_Colab_Attention.ipynb (Colab > GitHub > bu repo > notebook).
Deney: ImageNet başlangıcından orijinal ResNet50 üzerine spatial attention head'leri/global fusion. Aynı tamamlanmış final B 0.686400538 validation macro-F1 ile tek değişkenli karşılaştırma yapılacak; eski 8K B kullanılmayacak.

MyDrive'da CS423/experiments_final_B_reviewed_v1 erişilebilir olmalı: final_manifest.json, tamamlanmış genişletilmiş 10K boxes.json ve finetune_seed423_final_B_reviewed_v1/ içinde run.json, input_manifest.json, photo_ids.json, validation_metrics.json, validation_predictions.json, training_summary.json; best.pt bulunmalı (başlangıç ağırlığı olarak kullanılmaz). Gerekirse notebook başındaki BASELINE_ROOT/BASELINE_RUN yollarını kendi Drive yoluna düzelt. Laptop'a dosya indirmen gerekmez. Eksik proof/box durumunda durup bildir; eski 8K cache ile değiştirme ve detector/router'ı yeniden çalıştırma.

L4 tercih et; A100 da denenebilir. T4 FP16 micro-batch1/2 kullanır. MICRO_BATCH=None otomatik L4/A100 için4, T4/diğer CUDA için1 seçer; açık1/2/4 override yapılabilir; gerçek ilk-adım VRAM raporuna bak. Bellek veya %75 skor garantisi yok. OOM sonrası batch değişmesi gerekiyorsa yeni OUTPUT ve micro-batch1 kullan; checkpoint/lock imzasını değiştirme. Kendi OUTPUT'un CS423/improvements/attention_seed423_v1; aynı OUTPUT'u iki runtime'da kullanma. İlk setup kod commit'ini ve girdileri kilitler, resume aynı protokolde olur.

Tüm hücreleri sırayla çalıştır: Drive/paths -> setup -> train -> validate -> export. Data commit85317e74487cf5c55961223a07f2b39b1c80110d, train10169/validation300/test300 referansları sabit. Seed423, maksimum25 epoch, patience5, effective batch32, headlr1e-3/enclr3e-5/WD1e-4/384px/threshold0.5. Yeni eğitim ImageNet'ten başlar; final B ağırlıkları başlangıç değildir. Test/API/yeni veri/color jitter/manual type veya box kullanma. Baseline'ı değiştirme; notebook dışında eğitim kodunu, veriyi, demo ve sunumu değiştirme. Küçük sonuçları ve kısa raporunu kendi reports/improvement_attention/ klasöründe commit edip pushla; büyük dosyaları Drive linkiyle paylaş. Özel repo için gerekiyorsa yalnızca Colab Secrets GITHUB_TOKEN kullan, URL'ye token yazma.

Sonunda attention_small_results.zip, handoff_inventory.csv ve best.pt veya attention_full_handoff.zip için Ömer'in erişebildiği ayrı Drive linkini gönder. Üretilmişse attention gallery pakete girer; last.pt Drive'da kalsın. GPU/ilk-adım peak VRAM, en iyi epoch, validation macro-F1 ve final B farkını bildir. Hata varsa hücre/hata mesajını gönder; ağırlıkları/full ZIP'i GitHub'a yükleme.
```

## Copyable prompt: GradNorm friend

```text
CS423 projesinde yalnızca bağımsız GRADNORM deneyini Colab GPU'da çalıştırmanı istiyorum; Mac kullanıyorsan da Colab kullan. Encoder/attention deneylerini çalıştırma veya birleştirme.

Repo: https://github.com/omerksnl/Clothes-Indentifier
Açılacak notebook: notebooks/Training_Colab_GradNorm.ipynb (Colab > GitHub > bu repo > notebook).
Deney: ImageNet başlangıcından orijinal global-pool ResNet50 ve 12 classification task'ı için adaptif GradNorm ağırlıkları; auxiliary loss ağırlıkları sabit. Tamamlanmış final B'nin 0.686400538 validation macro-F1 skoru ortak baseline; eski 8K B değil.

MyDrive'da tamamlanmış CS423/experiments_final_B_reviewed_v1 klasörü erişilebilir olsun: final_manifest.json, tamamlanmış 10K boxes.json ve finetune_seed423_final_B_reviewed_v1/ altında run.json, input_manifest.json, photo_ids.json, validation_metrics.json, validation_predictions.json, training_summary.json; best.pt bulunmalı (başlangıç ağırlığı olarak kullanılmaz). Gerekirse notebook'taki BASELINE_ROOT/BASELINE_RUN yollarını düzelt. Dosyaları Mac'e indirmene gerek yok. Eksik proof/box olursa durup bildir; eski 8K cache kullanma, detector/router yeniden çalıştırma.

L4 tercih et, A100 da denenebilir; T4 FP16 micro-batch1/2 kullanır. MICRO_BATCH=None otomatik L4/A100 için4, T4/diğer CUDA için1 seçer; açık1/2/4 override yapılabilir, gerçek ilk-adım peak VRAM raporunu kontrol et. Bellek veya %75 skor garantisi yok. OOM nedeniyle batch değişecekse mevcut checkpoint/lock'u düzenleme: yeni OUTPUT seçip micro-batch1 dene. Kendi OUTPUT'un CS423/improvements/gradnorm_seed423_v1; aynı OUTPUT'u iki runtime'da açma. Setup code commit'ini ve girdileri kilitler, resume aynı protokolü gerektirir.

Hücreleri sırayla çalıştır: Drive/paths -> setup -> train -> validate -> export. Sabit data commit85317e74487cf5c55961223a07f2b39b1c80110d; train10169/validation300/test300 referansları. Seed423/maksimum25 epoch/patience5/effective batch32/headlr1e-3/enclr3e-5/WD1e-4/384px/threshold0.5 aynıdır. Eğitim final B attribute checkpoint'inden devam etmez, ImageNet'ten başlar. Test/API/yeni veri/color jitter/manual type veya box yok. Baseline dosyalarını değiştirme; notebook dışında eğitim kodunu, veriyi, demo ve sunumu değiştirme. Küçük sonuçları ve kısa raporunu kendi reports/improvement_gradnorm/ klasöründe commit edip pushla; büyük dosyaları Drive linkiyle paylaş. Gerekli özel repo erişimi için Colab Secrets GITHUB_TOKEN kullan; token'ı URL'ye yazma.

Bitince gradnorm_small_results.zip, handoff_inventory.csv ve best.pt veya gradnorm_full_handoff.zip için Ömer'in erişebildiği ayrı Drive linkini gönder. last.pt Drive'da kalsın. GPU/ilk-adım peak VRAM, en iyi epoch, validation macro-F1 ve final B farkını bildir; hata olursa hücre/hata mesajını gönder. Ağırlıkları/full ZIP'i GitHub'a yükleme.
```

## Interpretation and runtime status

These remain three independent fine-tuning ablations within the proposal; they
do not replace the classical/frozen/GPT baselines. The encoder variant includes
the pretrained pooling/head normalization plus a new 768-to-2048 projection interface; report that qualification.
GradNorm starts when the shared last-stage probe becomes trainable (epoch3);
earlier head-only epochs use static task weights. Only the12 selection tasks are
adaptively balanced; RGB/presence/applicability coefficients stay fixed.

First-step memory is warmup evidence, not proof the full unfrozen model fits.
Additional memory reports appear when last-stage/full-encoder training starts.
Attention still sees the frozen crop and cannot recover clothing that was cropped
out. Treat heatmaps as diagnostics, not causal explanations.

Only static syntax/interface checks were performed during preparation; no local
ML imports, installations, model downloads, tests, training or GPU work were run.
The first full runtime verification belongs to the Colab task owners.

Sources: [ConvNeXt V2 checkpoint](https://huggingface.co/timm/convnextv2_tiny.fcmae_ft_in1k),
[GradNorm paper](https://proceedings.mlr.press/v80/chen18a.html).

Record GPU and package differences against the baseline. A positive delta alone
does not establish statistical significance; report negative/failed runs too.
Do not start two training processes on the same GPU concurrently.
