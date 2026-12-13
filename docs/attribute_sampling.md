# Attribute-aware sampling

This experiment changes only the training sampler of Final B. The original ResNet50/global heads, 384px preprocessing, V3 loss and loss class weights are retained. It starts from ImageNet, not Final B weights. No encoder replacement, attention, GradNorm, new data, detection, test evaluation, or API requests are included.

Use [Training_Colab_Attribute_Sampling.ipynb](../notebooks/Training_Colab_Attribute_Sampling.ipynb) on Colab. Required Drive inputs are the completed Final B directory, `final_manifest.json`, expanded `boxes.json`, and baseline run proofs/predictions. They are available in the [shared experiment folder](https://drive.google.com/drive/folders/15vh-IBkcGGIYmEu93AyEHkg8PBG7bIPe). Add a Drive shortcut or set paths to an accessible copy; a sharing URL is not a filesystem path.

## Fixed protocol

- Data commit `85317e74487cf5c55961223a07f2b39b1c80110d`; 10,169 training, 300 validation and 300 test references.
- Original held-out order/targets and Final B crop pixels. Baseline validation macro-F1: 0.686400538.
- Training/source seed 423/423; encoder/head LR 3e-5/1e-3; decay 1e-4.
- Effective batch 32, micro-batch 4, maximum 25 epochs, patience 5; thresholds 0.5.
- Original warmup/unfreezing, LR schedule, optimizer, frozen BatchNorm and horizontal flip. L4/BF16 preferred; A100 supported. T4/FP16 with smaller micro-batch is a recorded environment difference.

## Sampling rule

Only training targets determine counts for `fabric_appearance`, `decoration`, `leg_shape`, `trouser_length`, and `collar_shape`. Count only known applicable categorical labels; decoration contributes positive non-`none` labels. Unknown, invisible and inapplicable encoded targets contribute no class.

For each observed class in a feature:

```text
rarity = min(3, sqrt((largest_class_count + 20) / (class_count + 20)))
photo_weight = max(1, rarity of each eligible label on that photo)
```

`WeightedRandomSampler` draws exactly 10,169 samples per epoch with replacement, using a separate Torch generator seeded by `423 + zero_based_epoch`. Validation is never resampled. Replacement reduces the number of distinct photos seen in an epoch; `history.json` records unique photos, duplicate draws, per-class/source/type draws, order hash and sampler RNG hash. This is an intentional training-distribution change, not additional data.

`sampling_protocol.json` and `sampling_weights.csv` retain the training counts, rarity values and ordered weight digest. They are included in run/checkpoint signatures. Resume restores model/optimizer/RNG from the last completed epoch and reconstructs the next sampler order from its epoch seed. An interruption within an epoch repeats that unfinished epoch from the last checkpoint. Changing inputs, weights, code, batch or hardware requires a fresh output; never edit old locks to force continuation.

## Execution and outputs

Run setup → sampling plan/train → validation → export. Setup freezes the code commit and dataset. Output defaults to `CS423/improvements/attribute_sampling_seed423_v1`; it is separate from baseline and resolution experiments. Do not use two runtimes for the same output.

CLI output streams into the notebook and a sibling `<output-name>_<command>.log` on Drive. Interrupting the cell terminates and waits for its child process before releasing the runtime marker. Earlier notebook copies may only show the parent-cell messages; checkpoints and `history.json` still record progress.

Select the checkpoint by total validation macro-F1. `comparison.csv`, `feature_comparison.csv`, `target_class_comparison.csv` and the visual analysis compare all attributes with Final B, including rare-class support/precision/recall and possible regressions in common classes. A one-photo class improvement is weak evidence. Validation is reused development data, not a new independent test.

Export `attribute_sampling_small_results.zip`, `handoff_inventory.csv`, and a separately accessible full handoff or weights link. Keep `last.pt` on Drive; do not commit checkpoints/caches/large ZIPs.

The completed [T4/FP16 run and verification](../reports/attribute_sampling/README.md) reached macro-F1 0.682109 versus Final B 0.686401. Its actual micro-batch was 1; the report separates these numerical/hardware differences from the intended sampling change.
