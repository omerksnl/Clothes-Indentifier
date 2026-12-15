# Report and presentation figure library

Prepared 15 December 2026. Browse the [visual gallery](gallery.html) or use the [complete source/caption inventory](inventory.json). There are 23 primary images and eight matching SVG chart exports. New chart labels and suggested captions are in English. Original screenshots and notebook plots retain their original language.

## Recommended selection

| Topic | Figure | Suggested placement |
|---|---|---|
| Annotation process | [Label Studio interface](annotation/label_studio_interface.png) | Dataset/annotation slide and report methods |
| Annotation conventions | [Six-category annotation guide](annotation/annotation_guide.png) | Report appendix; too dense for a full-slide image |
| Dataset imbalance | [Final B training distribution](current/final_B_data_distribution.png) | Dataset slide and report data section |
| Training and overfitting | [Final B learning curves](current/final_B_learning_curves.png) | Training/results slide; selected epoch 8 of 13 |
| Learning-rate and crop experiments | [V3 A/B/C/D comparison](current/v3_ablation.png) | Hyperparameter/ablation discussion |
| Historical hyperparameter evidence | [8K notebook parameter trials](historical_8k/cell_16_01.png) | Report experiment section or backup slide |
| Strong and weak attributes | [Final B per-feature F1](current/final_B_feature_f1.png) | Main results slide and report |
| Main category mistakes | [Final B garment confusion](current/final_B_garment_confusion.png) | Report results or backup slide |
| Trouser-detail errors | [Final B leg-shape confusion](current/final_B_leg_confusion.png) | Error analysis; useful for straight/tapered confusion |
| Localization failure | [Wrong target crop](current/wrong_target_crop.jpg) | Pipeline motivation and limitations slide |
| Saved validation crops | [Example 1](current/final_B_crop_mango_37061356_401bc8808e.png), [example 2](current/final_B_crop_lcw_w6ea97z8_54b396e176.png), [example 3](current/final_B_crop_lcw_w6y366z8_17e08a008a.png) | Qualitative analysis in the report |
| Alternative model experiments | [Completed follow-up experiments](current/completed_model_experiments.png) | Report experiment summary; refresh after pending color/leg results |
| Seed sensitivity | [Earlier B across three seeds](current/earlier_B_seed_stability.png) | Reproducibility section or backup slide |
| Four original approaches | [Same 100-photo historical comparison](historical_8k/cell_28_01.png) | Original classical/frozen/fine-tuning/GPT experiment discussion |

For the 12-slide presentation, select approximately six visuals: annotation interface, dataset distribution, wrong crop, learning curves, ablation and feature F1. Keep detailed confusion matrices and historical notebook galleries for the report or backup material. Do not add every image to the presentation.

## What the folders contain

- `annotation/`: an unchanged historical Label Studio capture and the existing annotation guide. The capture contains incomplete fields and demonstrates the interface; it is not evidence of a fully reviewed record. The Turkish guide is working documentation, not a replacement for the final schema and annotation rules.
- `current/`: eight English charts, a historical wrong-target example and three unchanged Final B validation-gallery images. Generated charts have both high-resolution PNG and editable SVG versions. Use PNG for easy insertion, SVG for scalable print/export.
- `historical_8k/`: all nine embedded PNG outputs extracted unchanged from the user's executed `Training_Colab_8K.ipynb`: frozen/fine-tuned learning curves, parameter trials, per-feature comparison, garment confusion, two error galleries, a ranked RGB error histogram and the common 100-photo GPT comparison. These are original saved outputs, not reruns.
- `sources/`: small Final B history, training-summary and validation-metric JSON files extracted from the verified handoff archive, plus the code cells associated with the historical notebook plots. Model weights, raw image datasets and executable notebook copies are not included.
- `inventory.json`: image sources, English captions, recommended placement, limitations, sizes and SHA-256 hashes. `gallery.html` displays all images locally without external assets or services.

## Interpretation and provenance

Final B figures refer to `final_B_reviewed_v1`: 10,169 training photographs and 300 validation photographs, validation macro-F1 0.6864005381 and garment-type accuracy 0.78. Its feature chart includes only the `final_B` rows of the saved analysis, excluding random-baseline rows. Feature sample counts are known reference labels, not the total dataset. Macro-F1 is not accuracy. The garment confusion contains 50 reference examples per category; the leg confusion contains 80 known labels. Zero-support reference rows and unused prediction columns are omitted without discarding counted errors.

The eight new charts use existing numerical results. They do not represent new model runs. The V3 A/B/C/D comparison and three-seed study belong to the earlier 8,383-photo training snapshot. A used an RTX 4050 while B/C/D used L4. The attribute-sampling follow-up used T4/FP16/micro-batch 1 while Final B used L4/BF16/micro-batch 4; it is not an isolated sampler-only comparison. The data-distribution figure includes 13 records with unknown garment type rather than silently assigning them to a class.

The historical 8K notebook contains test-set outputs, while Final B figures here use validation. The GPT comparison is restricted to its displayed common 100-photo test subset. Do not place these on a shared leaderboard with the 300-photo Final B validation score. Historical examples are selected illustrations, not estimates of error prevalence. Saved crop-gallery images show inputs; they do not by themselves demonstrate correct attribute predictions.

The historical parameter-trial plot also contains frozen-encoder comparisons affected by cache-dependent RNG initialization. Those frozen bars are not controlled causal evidence for learning-rate or weight-decay effects. The fine-tuned encoder-LR trial does not use that cache path. See [the documented issue](../training_issues.md) and [experiment reasoning](../report_materials/experiment_reasoning.md).

The handoff archive used for Final B figures has SHA-256 `4dfbe28516fbaad11857b1a7c1f548660fd5e97a722e2d99ba71e998269eb20b`. Its `model/history.json`, `model/training_summary.json`, `model/validation_metrics.json` and selected `model/validation_analysis/gallery/` images are preserved here without loading weights. Repository CSV sources are linked by relative paths in the inventory. The historical notebook source was the user's local Downloads copy; its PNGs were extracted without executing any cells.

Retail product photographs remain third-party imagery. Retain the retailer/photo identifiers when crediting examples. No demo screen, new photograph upload, training, inference, held-out test run or paid API request was used to prepare this collection. The report and presentation files themselves were not changed.
