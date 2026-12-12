# Independent model ablations

Three independent fine-tuning ablations against the same completed final B, validation selection macro-F1 **0.686400538**. They extend the fine-tuning part of the proposal; they do not replace its four-method grouping (classical, frozen, fine-tuned, GPT). No combined run is required. Consider combinations only after the individual changes help.

| Task | Notebook | Single change | Default Drive output |
| --- | --- | --- | --- |
| Encoder | `notebooks/Training_Colab_Encoder.ipynb` | ConvNeXtV2 Tiny `fcmae_ft_in1k`, global pooling, 2048 adapter, same heads | `CS423/improvements/encoder_seed423_v1` |
| Attention | `notebooks/Training_Colab_Attention.ipynb` | Original ResNet50 + spatial attention heads/global fusion | `CS423/improvements/attention_seed423_v1` |
| GradNorm | `notebooks/Training_Colab_GradNorm.ipynb` | Original global ResNet50 + adaptive 12 classification-task weights; auxiliary losses fixed | `CS423/improvements/gradnorm_seed423_v1` |

Use one Colab GPU runtime and a separate output directory per experiment; the host laptop operating system does not affect training. Data/artifacts live on MyDrive, not on the laptop. Each notebook freezes its resolved code commit and inputs in its own `execution_lock.json`, with its own active-runtime marker. Repeated execution resumes that task only. Do not run two runtimes against the same output or alter baseline files.

Frozen inputs: data commit `85317e74487cf5c55961223a07f2b39b1c80110d`; reviewed train10169, validation300, test300 references; completed final B `CS423/experiments_final_B_reviewed_v1/final_manifest.json`, its expanded `boxes.json`, and baseline run `finetune_seed423_final_B_reviewed_v1`. The run requires `run.json`, `input_manifest.json`, `photo_ids.json`, `validation_metrics.json`, `validation_predictions.json`, `training_summary.json`; preserve `best.pt` too when available. Baseline weights are never used to initialize training. Original 8K boxes/router outputs are not substitutes for the completed final B inputs. The CLI checks all train/validation crop pixels, IDs, targets and resume signatures. It reconstructs crops from frozen boxes, with no detector/router preparation step.

Same training controls: seed423, ImageNet start, maximum25 epochs, patience5, head LR1e-3, encoder LR3e-5, weight decay1e-4, effective batch32, 384px, threshold0.5. No color jitter (RGB targets), new data, user-selected garment types/manual boxes, held-out test evaluation or paid APIs. L4 preferred; A100 is an option. Automatic micro-batch is 4 for L4/A100 and 1 for other CUDA GPUs; explicit overrides 1/2/4 are allowed. T4 uses FP16; no memory-fit or 75% guarantee. Inspect actual first-step peak memory. Resume requires its existing signature; after OOM, use a fresh output with micro-batch1 if the batch must change.

Run notebook cells in order: mount Drive and set paths; freeze code/data and install Colab dependencies; train; validate; export. The notebooks pin timm1.0.15, transformers4.57.3 and Pillow12.0.0 without replacing Colab Torch/CUDA. Optional GitHub secret travels only in an environment HTTP header. Code checkout: `/content/clothes-improvements-code`; pinned data worktree: `/content/clothes-improvements-data`; frozen crop cache: `/content/shared_frozen_crops`.

CLI interface (the notebook supplies these paths):

```text
python -u -m src.training.improvement_experiments train|validate --variant encoder|attention|gradnorm --baseline-run BASELINE_RUN --manifest FINAL_MANIFEST --root PINNED_DATA_ROOT --boxes FINAL_B_BOXES --output OWN_OUTPUT --crop-cache /content/shared_frozen_crops --micro-batch 2
```

Deliverables per task: full ZIP (best weights/config/history/predictions/input proofs/analysis and attention gallery when available), inventory with hashes, and small results ZIP for the GitHub report. Send an independently accessible Drive link for `best.pt` or the full ZIP, plus small results and inventory. Keep `last.pt` on Drive for resuming. Do not commit weights/caches/full ZIP. No result is claimed until the Colab run and validation finish.
