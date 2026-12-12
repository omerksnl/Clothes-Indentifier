# V3 crop and learning-rate experiments

V3 uses data snapshot `d700aea20e5085509acdc27f5e06c7c0ae83a650`, the original 300/300 validation/test IDs, and seed 423. Historical training modules and checkpoint signatures remain unchanged. [Results](../reports/v3_20261212/results_and_analysis.md) and [three-seed analysis](../reports/v3_multiseed_20261212/multiseed_report.md) record actual runs and environments.

## Loss and inputs

`training_v3.py` normalizes masked losses across each effective batch of 32. Each micro-batch contributes its loss sum divided by shared window denominators: target class-weight sums for weighted cross-entropy and valid-element counts for multilabel, applicability, and color losses. Objective coefficients and architecture are unchanged. Feature-cache construction preserves Python, NumPy, and Torch RNG state before head initialization.

`pipeline_v3.py` derives immutable caches from completed V2 boxes, checking the parent protocol and digest. Upper/lower routing uses predicted family evidence, never reference labels. Cache policies, learning rates, and runs have separate outputs/tags and source signatures.

| Run | Input policy | Encoder LR | Comparison |
|---|---|---:|---|
| A | V2 crops | 1e-5 | Effective-batch loss versus legacy V2 |
| B | V2 crops | 3e-5 | Learning rate versus A |
| C | Upper crops, lower full image | 3e-5 | Lower-garment context versus B |
| D | Full image | 3e-5 | Localization policy versus B/C |

All runs start from ImageNet, with head LR 1e-3, weight decay 1e-4, maximum 25 epochs, and patience 5. Existing boxes are reused. A ran on RTX 4050; the B/C/D report records Colab L4 runs. Their wall times are not a controlled hardware comparison.

## Validation and thresholds

Select by validation macro-F1 and retain sigmoid probabilities. Five fixed garment-stratified validation folds support out-of-fold threshold evaluation; labels without adequate positive/negative support retain 0.5. Report default and cross-fitted scores together. Categorical fabric prediction is unaffected by multilabel calibration. Reused validation is development evidence rather than an independent test. Published B cross-fitting did not improve total F1, so default thresholds remain 0.5.

## B seed repetitions

Keep `--source-seed 423` for the source 8K router; set `--training-seed 466` or `2026` for a new attribute run. The legacy `--seed` is a training-seed alias; do not supply both flags. `run.json` records source/training seeds, with `seed` equal to the training seed. Model initialization, RNG, and epoch shuffle use the training seed.

Repetitions use the same data/split, frozen B/V2 boxes, policy `v2`, encoder LR 3e-5, head LR 1e-3, decay 1e-4, micro-batch 4, effective batch 32, BF16, maximum 25 epochs, patience 5, and thresholds 0.5. Use a separate output/tag for each seed and retain its real environment. Completed runs remain immutable; do not rewrite source signatures or use their weights to initialize a new repetition. No detector preparation, test evaluation, or API request is part of these comparisons.
