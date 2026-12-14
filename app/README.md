# Clothing attribute demo

Turkish React + FastAPI interface with a reusable inference adapter in `app/inference.py`.

## Guided interaction

The initial screen contains only the photo uploader. Upload starts garment detection and shows a loader. The user confirms the first proposed crop, rejects it to see a second distinct detection when available, or selects opposite corners manually. If no valid detection exists, the interface opens manual selection immediately. Rejecting a second proposal also opens manual selection.

Attribute inference starts after confirmation. The result shows the selected image on the left, the predicted garment type above it, and a ranked color palette with approximate Turkish names and HEX values on the right. The palette positions indicate hue/saturation, not points sampled from the garment. Clicking a color copies its HEX code. Only known applicable attribute outputs appear below the palette; known absence remains visible. The user can change the selection, start another photo or close the flow. Closing invalidates pending results so an old request cannot replace the reset screen.

Detection proposals are for this assisted interface. They do not modify the frozen training/validation routing policy or its benchmark. Selected boxes do not force the final predicted type. The revised flow has not undergone a new end-to-end UI/inference test; user review and real demo screenshots are pending.

## Local setup

```sh
pip install -r requirements-app.txt -r requirements-pipeline.txt
cd app/frontend && npm install && npm run build && cd ../..
python -m app.demo --source-model-dir /path/to/source_8k --crop-model-dir /path/to/B_run
```

Open `http://127.0.0.1:7860`. Both model directories need matching `best.pt` and `run.json`. Final B is a crop-trained model: pass it through `--crop-model-dir`, not the full-image `--model-dir` slot. The source router must match its training protocol. Model weights are distributed separately from Git. The current reference is `final_B_reviewed_v1`; the later color/leg data revisions do not change those trained weights.

For the original full-image model alone:

```sh
python -m app.demo --model-dir /path/to/source_8k
```

CPU and CUDA are supported; `auto` selects CUDA when available. Detection is substantially slower on CPU. Environment alternatives are `CLOTHES_MODEL_DIR`, `CLOTHES_PIPELINE_V2_DIR`, `CLOTHES_SOURCE_MODEL_DIR`, and `CLOTHES_DEVICE`. Add `--examples photo1.jpg photo2.jpg` for local examples. The default server is local-only (`share=False`).

## Colab

Open [Demo_Colab.ipynb](../notebooks/Demo_Colab.ipynb), set source and crop-model Drive paths, then run cells in order. Private repositories can use the `GITHUB_TOKEN` Colab Secret. The temporary Gradio share URL works while the runtime stays active. Updating the model paths requires reloading the model and restarting the server cells. Uploaded images are not saved to Drive.

## Selection and outputs

The guided interface uses the highest-ranked upper and lower category queries to propose up to two distinct detected regions. The user confirms the analyzed region instead of selecting a category hint. Manual selection bypasses detection and uses the selected extent without additional padding. In full-image-model-only mode, the user selects the region manually because no detector/router pair is configured.

Changing the selection clears previous outputs. Fit, fiber percentages and presentation are not inferred. Hidden/unknown outputs are omitted rather than shown as established facts. Model scores are not calibrated accuracy percentages. Uploaded images use temporary local storage cleaned up on session close/reset and are not copied into the dataset or Drive. The default launcher is local-only (`127.0.0.1:7860`).

## Evaluation

The original B checkpoint (seed 423, best epoch 15, SHA-256 prefix `a60fff414b0c`) was exercised with the matching 8K router on Colab T4 and CPU. Its [300-photo validation replay](../reports/B_validation_demo_20261212/README.md) reproduced macro-F1 0.681852. Observed UI checks covered successive images, cleared results, and invalid-file handling; isolated request latencies are not speed benchmarks. macOS uses CPU unless supported through a different runtime.

[Target-selection diagnostics](../reports/target_selection_20261212/README.md) compare automatic and assisted crops on a small biased cohort. User-assisted results are separate from the automatic benchmark. The later [Final B report](../reports/final_B_20261212/README.md) records its own training/validation results; this does not imply those newer weights were used in the original demo replay.
