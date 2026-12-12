# Final B training

[Training_Colab_Final_B.ipynb](../notebooks/Training_Colab_Final_B.ipynb) trains B from ImageNet using **10,169 reviewed training photos**, with the original **300 validation and 300 test references**. Data snapshot: `85317e74487cf5c55961223a07f2b39b1c80110d`. The [completed-run report](../reports/final_B_20261212/README.md) records validation macro-F1 0.686400538 and the actual training environment.

## Inputs

- Pinned training CSV and manifest pin from `reports/final_training_prep_20261212/`.
- Source 8K seed-423 router directory containing `run.json`, `best.pt`, and `photo_ids.json`.
- Completed automatic V2/B `boxes.json` and original seed-423 B `input_manifest.json`.
- A persistent Drive output directory distinct from historical runs.

`build-manifest` checks the LF-canonical CSV hash, current review evidence, duplicate IDs/hashes, and cross-split groups. Records retain `photo_id`, repository-relative `image_path`, original-image hash, targets, review provenance, group, source, presentation, labeler, and stratum. Review evidence is [recorded separately](../data/inceleme/ai_cross_review_20261212/README.md); labels are AI-reviewed, not human-verified.

Held-out IDs, order, images, and encoded targets come from snapshot `d700aea20e5085509acdc27f5e06c7c0ae83a650`, not corrected current labels. Their combined signature is `6a140e2f4fbcb98718d437b96082e6867c7868976fcced89da617da034080ec6`. Grouping includes known product/gallery/perceptual relatives; arbitrary group strings alone do not prove visual independence.

## Execution

Run cells in order: setup → preflight → crop preparation → train → validation → export.

| Setting | Value |
|---|---|
| Training/source seed | 423 / 423 |
| Encoder / head LR | 3e-5 / 1e-3 |
| Weight decay | 1e-4 |
| Effective / micro-batch | 32 / 4 |
| Maximum epochs / patience | 25 / 5 |
| Thresholds | 0.5 |
| GPU / precision | L4 or A100: BF16; T4: FP16 |

Keep Colab's Torch/CUDA stack and record actual package/hardware versions; Pillow 12.0.0 matches the earlier crop environment. The automatic router uses predicted probabilities rather than reference types or manual boxes.

Matching existing boxes are copied into a new cache. Only missing train/validation boxes are detected; test images are not prepared or scored. Held-out targets and crop pixels must match saved proofs; reused training crop pixels also match, while reviewed training labels may differ.

For interruptions, reuse the same output/tag and execution lock. Completed runs are reused. Changed data, settings, or source signatures require a new output/tag; do not rename a checkpoint or bypass mismatch checks. A genuinely new run starts from ImageNet, not previous B weights.

## Outputs and interpretation

Validation produces per-feature metrics/confusions, source/presentation/type breakdowns, predictions, and error examples. Compare old B only on identical validation IDs and references. More data and label corrections changed together, so this is not a data-volume-only ablation.

Export weights/config, history, summary, input proofs, validation files, and box protocol. Keep `last.pt` in Drive for resume; commit small reports, not large checkpoints/caches/ZIPs. Separate weight distribution requires an accessible download link, not only a private MyDrive path. In the demo, load B into the crop-model slot and retain the matching source router.

This notebook has no test or paid API action. Final independent test evaluation follows model selection.
