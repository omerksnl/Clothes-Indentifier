# V3 experiment plan

Implement with the writing-plans and test-driven-development workflows. Keep the
legacy training, pipeline and resume modules unchanged: their source fingerprints
protect existing checkpoints. Use the fixed d700aea20 data snapshot, original
300/300 held-out IDs, seed 423 and RTX 4050/BF16/micro-batch 4 throughout.

## Design

`training_v3.py` calculates masked loss denominators over each effective batch of
32. Each micro-batch contributes a sum divided by those shared denominators.
Weighted cross-entropy uses the full window's sum of target class weights;
multilabel/applicability/color losses use their corresponding valid element counts.
The objective coefficients and model architecture remain unchanged. Feature-cache
construction preserves Python, NumPy and Torch RNG state before head initialization.

`pipeline_v3.py` derives immutable caches from the completed v2 boxes, checking the
parent protocol and digest. Policies are v2 crops, upper crops/lower full image, and
full image. Upper/lower selection uses predicted family evidence, never reference
labels. Each policy gets a separate output; runs and learning rates get separate
tags. Training and policy source signatures are recorded explicitly.

## Experiments

| Run | Policy | Encoder LR | Comparison |
|---|---|---:|---|
| A | V2 crops | 1e-5 | New loss versus completed legacy v2 |
| B | V2 crops | 3e-5 | LR only versus A |
| C | Upper crops, lower full image | 3e-5 | Lower context only versus B |
| D | Full image | 3e-5 | Localization policy versus B/C |

All runs use ImageNet initialization, head LR 1e-3, weight decay 1e-4, up to 25
epochs and patience 5. No old checkpoint is continued under the new objective.
Existing boxes are reused; detector preparation is not repeated.

After selecting a run by validation F1, save multilabel sigmoid probabilities.
Use five fixed garment-stratified validation folds for out-of-fold threshold
evaluation; keep 0.5 for labels without adequate positive/negative calibration
support. Report default and cross-fitted predictions together. This reused
validation remains development evidence, not an independent test. Fabric is
categorical and is not affected by multilabel threshold calibration.

## Checks and delivery

- [ ] Reproduce loss/gradient differences; verify shared-window normalization for
  full/partial batches and missing labels with a small CPU regression.
- [ ] Check cache RNG isolation and immutable predicted-family policies.
- [ ] Review cache/protocol/checkpoint safety and calibration fold separation.
- [ ] Run A–D sequentially on the local GPU, preserving epoch checkpoints/logs.
- [ ] Compare identical validation IDs/targets; save metrics, histories, timing,
  per-feature changes and cross-fitted calibration results.
- [ ] Push the results and response to the earlier analysis. Distinguish measured
  effects from hypotheses; do not claim that a particular F1 gain is guaranteed.

Do not run the test set, change labels, call paid services, retrain GPT, or touch
the parallel demo/error-analysis work. Frozen RNG isolation is checked here;
new frozen HP runs are outside this crop/learning-rate experiment series.

## B seed repetitions

The router stays at `--source-seed 423`; use `--training-seed 466` or
`--training-seed 2026` for the new attribute network. The legacy `--seed` flag
remains an alias for the training seed; do not pass both training flags.
`run.json` records `source_seed`, `training_seed` and `seed` (the latter equals
`training_seed`). Model initialization, Python/NumPy/Torch RNG and epoch shuffle
use this training seed. Loading the source configuration must not overwrite it.

Use distinct tags and output directories, policy `v2`, encoder LR `3e-5`, head LR
`1e-3`, decay `1e-4`, micro-batch 4, effective batch 32, BF16, 25 epochs and
patience 5. Keep the d700aea20 data/split and the completed B run's exact frozen
V2 parent boxes. No box preparation, A/C/D retraining, test evaluation or paid API
requests belong to these repetitions. Thresholds remain 0.5.

The seed fix changes the V3 wrapper signature. Existing completed runs stay
immutable; do not rewrite their signatures, reuse their tags, or bypass cache
checks. New outputs can derive identical crop entries from the verified V2 parent
without running a detector. Baseline B artifacts and actual download access must
be verified before claiming matched inputs or publishing a three-seed comparison.
