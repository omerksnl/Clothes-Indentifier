# Training limitations and troubleshooting

| Issue | Cause and handling |
|---|---|
| Training module missing in Colab | Checkout predates the training code. Setup checks required files and locks the resolved code/data commit. |
| Classical training slow or silent | Earlier per-head optimization was expensive. The current path caches HSV/HOG/LBP features, uses SGD-hinge heads, and reports progress/checkpoints. Some historical heads reached the 100-iteration limit; convergence is not guaranteed. |
| Data/code/settings signature mismatch | An existing output was opened with changed inputs. Inspect the reported differences; use a new tag for real changes. Only explicitly verified metadata migrations are accepted. |
| Run completes immediately or starts at a later epoch | A completed run is reused, or an interrupted checkpoint resumes. Use a new output/tag for a new experiment. |
| Reviewed AI labels appear pending | Raw delivery status and current per-photo review fingerprints are separate. Training accepts matching AI review evidence without marking it human verification. New deliveries are not automatically approved. |
| GPU absent or unsupported BF16 | Colab requires a GPU runtime. T4 uses FP16; L4/A100 can use native BF16. High-RAM CPU is not a GPU allocation. |
| Expanded grouping conflicts with a fixed split | Gray pHash can chain similar silhouettes. Candidate pairs also require 64×64 RGB mean absolute difference ≤3 and at most 1% of pixels with channel difference >12. Product-family/SHA/manual-alias links remain. Real conflicts still stop preparation. |

## Historical frozen-encoder comparison

The original 8K frozen training seeded RNG before constructing the feature cache. A cold cache consumed Torch RNG while building ResNet/DataLoader state; a warm cache skipped those steps. Heads initialized afterward, so the same seed did not guarantee the same initial head weights. Cache construction also affected wall time. Those frozen HP comparisons cannot isolate learning-rate or weight-decay effects and should not be reported as controlled improvements.

V3 isolates feature-cache construction from RNG. Historical 8K runs/checkpoints are preserved; the fix does not retroactively validate them. Fine-tuned encoder-LR runs do not use the frozen cache path; the historical validation F1 change 0.644045 → 0.676854 remains a single-seed result.

## Split expansion

The color check prevents silhouette similarity alone from establishing a duplicate; it is not a complete duplicate detector. Grouping is versioned in `splits.json`. During the 8K preparation fix, 8,983 photos were regrouped while preserving the original 600 held-out IDs and training order. Historical 3K/5K files remain unchanged. A local audit does not replace the actual Drive split preflight.

## Crop signatures and hardware transitions

A pipeline run stopped after epoch 9 on L4/BF16/micro-batch 16 and resumed on T4. The original signature hashed PNG file bytes, which may change with metadata/compression even for equal pixels. The old run lacked per-image pixel proofs, so its historical pixel identity cannot be established retrospectively.

`pipeline_resume.py` creates a separate continuation, preserving parent files and validated best/last/history, optimizer, and RNG state. Current crops are checked against original images and boxes; RGB dimensions/pixels and the ordered input manifest are then frozen. Real pixel, box, order, label, or setting differences stop continuation. Subsequent resumes use the continuation's own checkpoint.

Cross-GPU continuation requires explicit `--allow-hardware-transition` and retains the previous hardware history. Precision and micro-batch-based masked-loss normalization can alter gradients despite the same effective batch. Such a run is a mixed-hardware continuation, not a controlled single-device repetition. Historical scores are not presented as newly remeasured pixel-manifest results; inconsistent checkpoint/history files are preserved for inspection.

Record the actual code/data version, GPU, cause, fix, and measured outcome for new issues. Wall times with different hardware or cold/warm caches are not direct algorithm speed comparisons.
