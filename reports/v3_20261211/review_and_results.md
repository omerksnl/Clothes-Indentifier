# V3 partial results and handoff

The local queue was stopped at the user's request. **Only experiment A is
complete.** Ignore the partial B checkpoint; teammates should run B, C and D.
No test evaluation or paid API request was made. Threshold calibration has not
been run. This is single-seed validation evidence, not a completed four-run study.

## Completed experiment A

Same frozen d700aea20 data, 8,383 train / 300 validation, seed 423, V2 boxes,
ImageNet initialization, RTX 4050 Laptop, BF16, micro-batch 4, effective batch 32.
Head LR 1e-3, encoder LR 1e-5, weight decay 1e-4, epochs 25, patience 5.
V3 uses shared effective-batch loss denominators; legacy modules remain unchanged.

| Method | Validation macro-F1 | Type accuracy | All known discrete fields correct | RGB MAE ↓ |
|---|---:|---:|---:|---:|
| Full image 8K | 0.645101 | 78.00% | 25.33% | 33.615 |
| Legacy V2 | 0.661123 | 79.33% | 30.67% | 33.002 |
| V3 A | **0.669418** | **80.00%** | **34.00%** | 33.375 |

A completed 20 epochs; best checkpoint: epoch 15. Recorded model training time:
72.3 minutes; the full train command including input checks/materialization:
75.3 minutes. The measured V3 runtime is longer than the earlier ~54-minute V2
training record; do not reuse that estimate as a V3 measurement.

A minus legacy V2: +0.008295 macro-F1, two more correct garment types, and ten
more photos with all known discrete fields correct. RGB MAE worsened by 0.373.
This is a modest aggregate improvement, not evidence that every attribute improved.

Evidence: `summary.csv`, `features.csv`, `A_history.json`, `A_run_record.json`.
Checkpoint/history consistency and matching validation reference hashes were checked.

## Response to the earlier analysis

- **Confirmed:** the old masked-loss means depend on micro-batch partitioning.
  V3 normalizes all micro contributions using the same effective-window valid
  counts (and class-weight sums for weighted cross-entropy). CPU regression checks
  reproduce full-window loss and gradients, including partial/empty masks.
- **Confirmed:** cold frozen-feature cache construction changes RNG state before
  head initialization. V3 protects Python, NumPy and Torch RNG during cache work.
  This check is not a new completed frozen hyperparameter study.
- **Worth testing:** higher encoder LR and preservation of lower-body context.
  They remain scheduled hypotheses B/C/D, not established dominant causes.
- **Worth testing:** multilabel threshold calibration. Save sigmoid probabilities
  first, and use disjoint fit/score folds. Fabric appearance is categorical and
  does not use the multilabel 0.5 threshold. The existing reused validation set
  cannot become an independent final test through cross-fitting.
- **Correction:** the earlier majority comparison mixes dataset-wide proportions
  with validation scores. Fit a predictive constant baseline on training records,
  score it on the same validation photos, and define applicability handling.
- **Correction:** a high accuracy/micro-F1 gap alone does not prove that only the
  majority class was learned. For example, old V2 fabric recall was 0.652 on knitted
  (46 cases) and 0.875 on denim (8 cases); rare classes still need separate analysis.
- **Unproven mechanism:** losing ankle context or including more background color
  must be checked against actual images/crops. Aggregate differences between two
  separately trained models cannot identify those causes on their own.
- **Cost correction:** comparing new loss implementations or micro-batch settings
  requires matched reference runs. One run cannot establish a two-setting comparison.

## Teammate continuation

Do not retrain A and do not resume the discarded B checkpoint. Train fresh runs:

| Experiment | Crop policy | Encoder LR | Compare against |
|---|---|---:|---|
| B | `v2` | 3e-5 | Completed A: LR hypothesis |
| C | `upper_only` | 3e-5 | B: lower-body context hypothesis |
| D | `full_image` | 3e-5 | B/C: full-image control |

Keep source data, split, seed, head LR, weight decay, epoch limit, patience and
micro-batch fixed. Policies use predicted upper/lower family evidence, not ground
truth. Reuse completed V2 boxes; no detector rerun is needed. Use separate output
folders for policies and fresh tags for interrupted/incompatible runs.

`src.training.v3_experiments` always queues A–D. For B/C/D-only handoff, use
`src.training.pipeline_v3` directly or adapt only the orchestration to skip A;
do not silently start A again. B and A share crop policy/output cache; C and D
have their own derived caches. Preserve training source signatures and manifests.

If using another GPU/Python/package environment, do not edit old run.json or bypass
compatibility checks. Start fresh runs and record the differences. A comparison
against the RTX 4050 A reference then has environment limitations; a clean causal
claim requires a matched reference. Do not claim that fixed effective batch alone
eliminates dropout, precision and hardware differences.

After B/C/D, compare the same 300 validation IDs/targets and all feature metrics,
RGB error, exact match, timing and class support. Choose a run on validation,
then use `thresholds_v3.crossfit` with its saved multilabel probabilities. Keep
rare labels at 0.5 when calibration support is insufficient. No new test/GPT run.

Large checkpoints and raw per-photo artifacts are local handoff files, not Git
objects. The handoff archive contains A and the source/cache prerequisites, **no B
checkpoint and no image copies**. Reconstruct the frozen snapshot images from the
repository's raw images before running the source integrity checks.
