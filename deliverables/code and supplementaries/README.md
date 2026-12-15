# code and supplementaries

This package is for the **Code and supplementary material** upload. Submit the course-specific report separately. The title and archive name are intentionally course-neutral.

[Download the GitHub release](https://github.com/omerksnl/Clothes-Indentifier/releases/tag/code-and-supplementaries-20261215)

## Included

- Python source for collection, annotation, model training, metrics and inference.
- React/FastAPI application source and frontend dependency lockfile.
- Colab notebooks and requirements files.
- Recorded small experiment results, validation predictions and analysis galleries.
- Annotation definitions, protocols, technical documentation and sourced figures.
- The editable 12-slide presentation, outline and presentation assets.
- A package manifest with the source commit, file sizes and SHA-256 hashes.

## Excluded

Course report DOCX/PDF/Markdown files, dataset photos and annotation tables, model checkpoints, caches, environments, Git history, frontend dependencies/build output, secrets and unrelated local/uncommitted changes are excluded. Product photographs used as a few documented qualitative figures remain credited third-party examples, not a bundled training dataset.

The archive is **code and supplementaries.zip**. It is a source-and-evidence snapshot, not a complete offline training environment. Data and pretrained/trained weights must be obtained separately as described below.

## Setup

Create a clean Python environment. Training reproductions should retain the actual recorded Torch/CUDA environment rather than blindly upgrading packages. See [recorded training environment](../../docs/report_materials/environment.md).

```sh
python -m venv .venv
# Activate .venv using the command appropriate for your shell.
python -m pip install -r requirements-app.txt -r requirements-pipeline.txt
```

The frontend requires Node.js/npm. From the project root, run each command in order:

```sh
cd app/frontend
npm ci
npm run build
cd ../..
python -m app.demo --source-model-dir /path/to/source_8k --crop-model-dir /path/to/final_B --port 7860
```

Open `http://127.0.0.1:7860` in a browser on that computer. Each model directory needs its matching `best.pt` and `run.json`. The source router also supplies protocol-specific files for training reproduction. CPU inference is available; automatic detection is substantially slower than on GPU. See [application instructions](../../app/README.md).

## External artifacts and reproduction

- Repository and versioned dataset: https://github.com/omerksnl/Clothes-Indentifier
- Final B data snapshot: `85317e74487cf5c55961223a07f2b39b1c80110d`.
- Source/frozen held-out snapshot: `d700aea20e5085509acdc27f5e06c7c0ae83a650`.
- Final B handoff: https://drive.google.com/file/d/1wXSfOrrnyBzPo8cPC9JgAR5TrKl948Ec/view
- Matching source 8K router: https://drive.google.com/drive/folders/1NlwJubffeyqsQOTCWBdrkrySLjwrH5UO
- Shared follow-up experiment artifacts: https://drive.google.com/drive/folders/15vh-IBkcGGIYmEu93AyEHkg8PBG7bIPe

Drive links require the owner's sharing permission; a link is not proof of public access. Do not substitute a different source checkpoint if access is unavailable. Detector and ImageNet weights are retrieved by the documented libraries when not cached; initial setup may require network access. Data remain subject to their original owners' rights and are not relicensed by this package.

The archive omits `data/`. To obtain the pinned data separately, use a separate checkout:

```sh
git clone https://github.com/omerksnl/Clothes-Indentifier.git clothes-data
git -C clothes-data checkout --detach 85317e74487cf5c55961223a07f2b39b1c80110d
```

Use the notebook setup to select the appropriate data/code checkouts rather than copying current labels over a historical snapshot. [Final B protocol](../../docs/training_final_B.md) documents the training CSV/pin, original held-out references, review evidence, source run and crop-manifest prerequisites. If any input is unavailable, report the missing artifact; do not bypass its checks.

Entry points:

| Purpose | Notebook |
|---|---|
| Original three local methods | `notebooks/Training_Colab_3K.ipynb`, `Training_Colab_5K.ipynb`, `Training_Colab_8K.ipynb` |
| Final reviewed-data B | `notebooks/Training_Colab_Final_B.ipynb` |
| Encoder, attention, GradNorm | `Training_Colab_Encoder.ipynb`, `Training_Colab_Attention.ipynb`, `Training_Colab_GradNorm.ipynb` |
| Resolution | `notebooks/Training_Colab_Detail_576.ipynb` |
| Color / leg branches | `Training_Colab_Color_Improvement.ipynb`, `Training_Colab_Leg_Shape_Improvement.ipynb` |

Training is optional and consumes compute. It is not required to inspect the saved results or use existing demo weights. Paid API calls are not needed for the archive: historical GPT outputs are cached in the documented experiment records. Do not treat the separate color and leg runs as a measured combined checkpoint. Historical tests and recent validation results have different scopes, as documented in [evaluation notes](../../docs/report_materials/data_and_evaluation.md).
