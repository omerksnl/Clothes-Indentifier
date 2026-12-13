# Attribute-aware sampling — 13 December 2026

The capped rarity sampler did **not improve total validation macro-F1** over Final B: **0.682109 vs 0.686401** (−0.004292). Collar shape and trouser length improved, but fabric appearance and neckline shape regressed. Retain Final B as the overall validation reference.

## Run and comparison

The original ResNet50/global heads, 384px input, V3 loss, loss class weights, staged unfreezing and horizontal flip were retained. Only the algorithmic sampling policy changed: train-only rarity weights capped at 3, with 10,169 replacement draws per epoch. Source data, crop pixels and fixed 300 validation/300 test references match Final B.

- Data commit: `85317e74487cf5c55961223a07f2b39b1c80110d`; executed code: `a503fa3629b2eb4e193f6cdf9acc6b7788b4674f`.
- 10,169 training photos; training/source seeds 423/423; ImageNet initialization, not continuation from Final B.
- Encoder/head LR 3e-5/1e-3, weight decay 1e-4, effective batch 32, maximum 25 epochs, patience 5, thresholds 0.5.
- **Actual environment:** Colab Tesla T4 (14.56 GiB), FP16, micro-batch 1. Final B used L4/BF16/micro-batch 4. Packages match shared baseline versions; exact records are in [run.json](run.json).
- **21 epochs completed; best epoch 16.** Training took 9,827.48 seconds (163.8 minutes), including trainer initialization. Peak allocated VRAM was 0.552 GiB, not total device memory. The FP16 scaler skipped four optimizer steps after detecting overflow.

This is a single-seed development-validation comparison with hardware, precision and micro-batch differences. It does not isolate the sampler's causal effect. Wall times also differ in hardware, batch and completed epochs and are not an algorithm speed comparison. The independent test and paid APIs were not run.

| Metric, same 300 validation photos | Final B | Sampling |
|---|---:|---:|
| Selection macro-F1 | **0.686401** | 0.682109 |
| Garment-type accuracy | 78.00% | **78.67%** |
| All known discrete fields correct | 34.00% | **35.67%** |
| RGB MAE, 0–255 ↓ | **32.767** | 35.291 |

## Targeted features

| Feature | Final B F1 | Sampling F1 | Change |
|---|---:|---:|---:|
| Fabric appearance | 0.4229 | 0.3095 | −0.1134 |
| Decoration | 0.4552 | 0.4805 | +0.0253 |
| Leg shape | 0.5519 | 0.5536 | +0.0017 |
| Trouser length | 0.6481 | 0.7199 | +0.0718 |
| Collar shape | 0.6539 | 0.7052 | +0.0513 |

The descriptive mean of these five feature scores rose only from 0.5464 to 0.5537; it was not the checkpoint-selection criterion. Neckline shape, outside the targeted set, fell from 0.7232 to 0.6406. [All feature changes](feature_comparison.csv) and [class support/precision/recall](target_class_comparison.csv) retain the complete comparison.

Observed class-level tradeoffs:

- **Cropped trousers:** recall 3/8 → 4/8; F1 0.429 → 0.533. **Tapered legs:** recall 6/14 → 10/14, but straight-leg recall fell 20/31 → 16/31. The aggregate leg-shape gain is therefore negligible.
- **Floral decoration:** recall 1/4 → 2/4. **Logo:** still only 1/6 found. **Geometric decoration:** recall 1/8 → 0/8. Rarity sampling did not consistently recover the missing small details.
- **Denim:** recall remained 7/8, while false positives rose from 2 to 12; precision fell 0.778 → 0.368. This directly contributes to the fabric F1 regression. Corduroy's validation support is one photo; its F1 fell 0.667 → 0, so that class result is highly unstable.
- Turtleneck and mock-neck recall each improved by one photo, with supports of 3 and 6. These small counts limit the strength of the apparent collar gain.

Replacement sampling exposed **6,020–6,159 distinct photos per epoch** (mean 6,114.6), compared with all 10,169 under the original shuffled pass. The remainder were repeated draws, not new images. Existing loss class weights stayed active alongside sampling. This combined emphasis and lower per-epoch diversity are possible explanations worth testing, not demonstrated causes.

## Verification and artifacts

The saved 300 predictions reproduce total/feature F1, type accuracy, exact match, RGB MAE and color presence metrics. Training-only weights were independently regenerated; source signatures, membership, target fingerprints and frozen input proofs match. All **62 inventory entries** were checked against downloaded bytes, the baseline inputs or Google Drive SHA-256 metadata. No local model inference or retraining was used for this audit. See [verification.json](verification.json).

Inventory hashes describe original export bytes. The versioned CSV exports retain their original line endings so Git normalization does not change those hashes; the full visual analysis and bulky input proofs remain in the Drive packages.

- [Small results ZIP](https://drive.google.com/file/d/1mbgHIaRIongtahW_Qn4RsTagVl_oduiT/view): 2,201,082 bytes; SHA-256 `3a7fdb75c98dfddbb30180cd8f9a04e58d0796eebd64d175495721dcb606b5ae`.
- [Full handoff](https://drive.google.com/file/d/1Bh0okr9WDyeHm-LRVzz2jS3ZQb1kN7no/view): 98,743,606 bytes; SHA-256 `578dc393d0f6521d1d02528e1cc0ef7532ddf5a02c74770b027079160ed77bab`.
- [Best weights](https://drive.google.com/file/d/1K-0Rliz_GqpaVyE8uut7a-pkaS7kxbz_/view): SHA-256 `ec74214da28a5c7a071e8d87eb0eb47490b607c49d4e5cfd76874110c016335c`.
- [Drive run folder](https://drive.google.com/drive/folders/1dG0s5Gec8H7c7h9L-zuw6XCFcEXXMX8y) retains the weights, original sampling CSV, frozen input proofs, full visual error analysis and resumable `last.pt`. Access requires the project owner's Drive permission; these links do not change sharing settings.
- [Protocol](../../docs/attribute_sampling.md), [training history](history.json), [inventory](handoff_inventory.csv), [validation predictions](validation_predictions.json).

The Colab GPU runtime was released after the completed exports and checks. Demo weights, dataset labels and report/presentation drafts were not changed.
