# Clothing Attribute Recognition

Classify garments and predict their visible attributes from retail photographs. The React/FastAPI demo proposes a garment, asks for confirmation, and offers a second detection or manual selection before attribute analysis.

The six categories are `tshirt` (including polo shirts), `shirt`, `trousers` (including jeans), `sweatpants`, `sweater`, and `sweatshirt` (including hoodies). Predictions include neckline, collar, sleeve and trouser shape, pattern, decoration, hood, fabric appearance, and representative RGB colors. Fit and fiber percentages are source metadata rather than visual predictions.

## Data

The raw collection contains **17,000 products**. The working selection contains **10,800 photos: 10,769 labeled and 31 excluded**. Final B uses 10,169 training photos and the original fixed validation/test sets of 300 photos each (50 per garment category). Product-family and image grouping prevents known relatives crossing splits; unavailable attributes are masked.

Labels are AI-assisted with a second visual AI review; annotation origin, model, reviewer, corrections, and review fingerprints are retained. This is not an independently human-verified benchmark. See the [data overview](data/README.md), [annotation rules](docs/data_labeling.md), and [review coverage](data/inceleme/ai_cross_review_20261212/README.md).

## Methods and results

| Method | Approach |
|---|---|
| Classical | Cached HSV/HOG/LBP features, linear SGD-hinge classifiers and RGB regression |
| Frozen encoder | ImageNet ResNet50 features with trainable attribute heads |
| Fine-tuned encoder | ResNet50 and attribute heads trained jointly; later runs use automatic garment crops |
| API baseline | Cached GPT image predictions; evaluated separately on the documented 100-photo subset |

The latest completed automatic crop models use the same 300-photo validation set and default thresholds of 0.5:

| Model | Training photos | Selection macro-F1 | Type accuracy | RGB MAE ↓ |
|---|---:|---:|---:|---:|
| V3 B, seed 423 | 8,383 | 0.6819 | 79.33% | 33.22 |
| Final B, seed 423 | 10,169 | 0.6864 | 78.00% | 32.77 |

See the [final B comparison](reports/final_B_20261212/README.md), [A–D experiments](reports/v3_20261212/results_and_analysis.md), [three-seed analysis](reports/v3_multiseed_20261212/multiseed_report.md), and [validation error gallery](reports/B_validation_demo_20261212/README.md). These are development-validation results; assisted target-selection diagnostics are reported separately. More data and corrected labels changed together, so their individual effects are not isolated.

## Run the demo

```sh
pip install -r requirements-app.txt -r requirements-pipeline.txt
cd app/frontend
npm ci
npm run build
cd ../..
python -m app.demo --source-model-dir /path/to/source_8k --crop-model-dir /path/to/B_run
```

Open `http://127.0.0.1:7860`. Supply matching `best.pt` and `run.json` artifacts for both the source 8K router and the crop model. Large experiment weights are stored separately from Git. CPU inference is supported; GPU is recommended for automatic detection. See [demo setup and target selection](app/README.md) or [Demo Colab](notebooks/Demo_Colab.ipynb).

## Training

Use Colab GPU runtimes and persistent Drive output directories. Notebook setup locks code, data, and input signatures; interrupted runs resume their own checkpoints.

| Experiment | Notebook | Protocol |
|---|---|---|
| Final reviewed-data B | [Final B](notebooks/Training_Colab_Final_B.ipynb) | [Final B training](docs/training_final_B.md) |
| ConvNeXtV2 encoder | [Encoder](notebooks/Training_Colab_Encoder.ipynb) | [Independent ablations](docs/improvement_tasks.md) |
| Spatial attention | [Attention](notebooks/Training_Colab_Attention.ipynb) | [Independent ablations](docs/improvement_tasks.md) |
| Adaptive task weighting | [GradNorm](notebooks/Training_Colab_GradNorm.ipynb) | [Independent ablations](docs/improvement_tasks.md) |
| Attribute-aware sampling | [Sampling](notebooks/Training_Colab_Attribute_Sampling.ipynb) | [Sampling protocol](docs/attribute_sampling.md) |

The encoder, attention and GradNorm comparisons are complete; none exceeded Final B's total validation F1. Their reports are under `reports/improvement_*/`. [Attribute-aware sampling](reports/attribute_sampling/README.md) reached 0.6821 with mixed feature trade-offs. [Detail 576](reports/detail_resolution_576/README.md) subsequently reached 0.6911 while reducing type accuracy. Separate [color](reports/color_improvement/README.md) and [leg-shape](reports/leg_shape_improvement/README.md) branches reached RGB MAE 20.10 and leg F1 0.5800 respectively; these are not a measured combined checkpoint. Historical 3K/5K/8K notebooks remain available for reproduction. [Training issues](docs/training_issues.md) documents cache, grouping, and resume limitations affecting comparisons.

## Submission archive

The [code and supplementaries package](deliverables/code%20and%20supplementaries/README.md) contains source, notebooks, small result records, documentation and the shared slide deck. Submission reports remain local and are uploaded separately; datasets and model weights are linked rather than embedded in the archive.

## Repository layout

| Directory | Contents |
|---|---|
| `app/` | Demo and reusable inference adapter |
| `src/` | Collection, annotation, training, and evaluation code |
| `notebooks/` | Colab entry points |
| `data/` | Source records, photos, labels, review evidence, and dataset manifests |
| `reports/` | Experiment metrics, predictions, comparisons, and error analysis |
| `docs/` | Data definitions and reproducible experiment protocols |
| `deliverables/` | Course-neutral presentation and outline; current course reports stay local |

The final independent test should follow model selection. Validation reuse, uncertain reference labels, minority classes, and target selection remain limitations.
