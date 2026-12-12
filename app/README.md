# Clothing attribute demo

Turkish Gradio interface with a reusable inference adapter in `app/inference.py`.

## Local setup

```sh
pip install -r requirements-app.txt -r requirements-pipeline.txt
python -m app.demo --source-model-dir /path/to/source_8k --crop-model-dir /path/to/B_run
```

Open `http://127.0.0.1:7860`. Both model directories need matching `best.pt` and `run.json`. B is a crop-trained model: pass it through `--crop-model-dir`, not the full-image `--model-dir` slot. The source router must match its training protocol. Model weights are distributed separately from Git.

For the original full-image model alone:

```sh
python -m app.demo --model-dir /path/to/source_8k
```

CPU and CUDA are supported; `auto` selects CUDA when available. Detection is substantially slower on CPU. Environment alternatives are `CLOTHES_MODEL_DIR`, `CLOTHES_PIPELINE_V2_DIR`, `CLOTHES_SOURCE_MODEL_DIR`, and `CLOTHES_DEVICE`. Add `--examples photo1.jpg photo2.jpg` for local examples. The default server is local-only (`share=False`).

## Colab

Open [Demo_Colab.ipynb](../notebooks/Demo_Colab.ipynb), set source and crop-model Drive paths, then run cells in order. Private repositories can use the `GITHUB_TOKEN` Colab Secret. The temporary Gradio share URL works while the runtime stays active. Updating the model paths requires reloading the model and restarting the server cells. Uploaded images are not saved to Drive.

## Select the target

- **Automatic:** source-router probabilities guide garment detection.
- **Garment type:** a user hint guides detector queries without forcing B's final class.
- **Manual box:** click opposite corners around the visible garment, then analyze. This bypasses detection and uses the selected extent without added padding.

Changing the image or selection mode clears prior results and boxes. Ambiguous automatic candidates can fall back to the full image. Outputs cover visible type/attributes and representative colors; fit, fiber percentages, and presentation are not inferred. Unknown or hidden features remain uncertain.

## Evaluation

The original B checkpoint (seed 423, best epoch 15, SHA-256 prefix `a60fff414b0c`) was exercised with the matching 8K router on Colab T4 and CPU. Its [300-photo validation replay](../reports/B_validation_demo_20261212/README.md) reproduced macro-F1 0.681852. Observed UI checks covered successive images, cleared results, and invalid-file handling; isolated request latencies are not speed benchmarks. macOS uses CPU unless supported through a different runtime.

[Target-selection diagnostics](../reports/target_selection_20261212/README.md) compare automatic and assisted crops on a small biased cohort. User-assisted results are separate from the automatic benchmark. The later [Final B report](../reports/final_B_20261212/README.md) records its own training/validation results; this does not imply those newer weights were used in the original demo replay.
