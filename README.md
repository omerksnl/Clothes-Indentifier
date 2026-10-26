# CS423 — Clothing Attribute Recognition

A computer vision course project for recognizing clothing types and visual attributes from product photos, with a web demo planned for the final presentation.

**Course:** CS423 Computer Vision, Fall 2026  
**Track:** A — Application  
**Repository:** https://github.com/omerksnl/CS423  
**Status:** Project setup. Collection, annotation, training, and evaluation are not implemented yet.

## What we are building

The application will take a photo of a single garment and return its category and visible attributes, including neckline, collar, sleeve length, pattern, decoration, hood, colors, and fabric appearance.

The six initial garment categories are:

- `tshirt` — including polo shirts
- `shirt`
- `trousers` — including jeans
- `sweatpants`
- `sweater`
- `sweatshirt` — including hoodies

The initial focus is on flat-lay and hanger photos. Photos on models will be identified separately. Fit information such as `oversized` comes from product descriptions; it does not require manual region annotation. Material composition is optional source metadata, not a claim about what can be determined from pixels.

## Data workflow

1. Collect suitable photos and relevant product attributes from multiple permitted sources representing different clothing styles.
2. Normalize the extracted attributes and use them to prefill label rows.
3. Review the prefilled labels in Label Studio. Add or correct labels and draw the relevant regions or color points.
4. Generate training targets from the collected data and reviewed labels.
5. Train a pilot model, inspect its errors, and expand the dataset over time.

Carhartt WIP, Zara, and Reflect Studio are candidate sources. The final list will be selected by the team. We aim for roughly 10,000–15,000 distinct products, subject to usable coverage and label quality. This is a target, not a description of data already collected.

### Two linked data tables

| Table | One row represents | Purpose |
| --- | --- | --- |
| Scrape table | One photo and its product-source information | Keep extracted attributes and source links |
| Label table | One feature or annotated region for a photo | Store the current label, geometry, and review status |

`photo_id` connects the tables. `product_id` groups photos of the same product. All photos of a product must remain in the same dataset split.

The label table uses `photo_id, feature, label, coords, status`. Scraped values start with `coords=null` and `status=unreviewed`. Label Studio updates those rows rather than adding before/after duplicates. Some features, such as fit, remain source-derived and do not need a drawn region.

See [the data specification](docs/data_spec.md) and [the workbook](docs/dataset_template.xlsx) for field definitions, examples, and the collection-to-annotation mapping. The workbook contains fictional examples, not collected data.

## Planned comparison

We will compare:

1. Classical image features with conventional classifiers.
2. A frozen pretrained image encoder with trained attribute heads.
3. A fine-tuned image model with attribute-specific heads.
4. An open-weight vision-language model, with [Qwen3-VL-32B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-32B-Instruct) as the current candidate.

Validation data will guide model and prompt selection. Final evaluation will use held-out test photos with verified reference labels. Metrics will include per-attribute macro-F1 and accuracy, failure analysis, inference time, and computational requirements. Stochastic training runs will report variability where feasible.

The main full-image comparison will give both the classifier and VLM the same photos. Experiments using manually supplied test regions will be reported separately. Product descriptions and reference labels will not be given to the VLM during testing.

## Repository layout

```text
project/
├── app/                 # Planned web demo
├── src/                 # Future implementation
├── notebooks/           # Pilot experiments
├── data/
│   ├── raw/             # Downloaded images and source records; ignored
│   ├── interim/         # Working data; ignored
│   ├── annotations/     # Label Studio tasks and exports; ignored
│   ├── processed/       # Training-ready data; ignored
│   └── manifests/       # Split and data manifests; ignored
├── models/              # Weights and checkpoints; ignored
├── reports/             # Report, presentation, and selected results
└── docs/                # Data specification and example workbook
```

The folders are placeholders. There are no runnable scripts, dependencies, or installation commands yet.

### Data file locations

| File or folder | Contents |
| --- | --- |
| `data/raw/scraped_products.csv` | Collected product attributes, one row per photo |
| `data/raw/images/` | Downloaded photos; use `photo_id` in filenames |
| `data/annotations/labels.csv` | Prefilled and reviewed feature/region labels |
| `data/processed/training_data.csv` | Derived long-format training records, one feature/region per row |
| `data/manifests/splits.csv` | Photo/product mapping to train, validation, or test |

The CSV files initially contain headers only. Store `image_path` relative to the repository root, for example `data/raw/images/IMG01.jpg`. The four named CSVs are tracked; downloaded photos and other bulk data remain ignored. JSON values inside CSV cells must be properly CSV-quoted. Do not overwrite source records when generating processed training data.

## Working conventions

- Keep label names and project documentation in English.
- Commit code, documentation, the four agreed CSV files, and small approved examples. Keep dataset images, other bulk exports, model weights, credentials, and temporary outputs out of Git.
- Keep source data unchanged. Save reviewed labels separately and derive training files from them.
- Use `unknown` for missing information, not as a substitute for `absent`, `none`, or `collarless`.
- Respect source access conditions and image-use restrictions. Public accessibility alone does not establish redistribution rights.
- Record reused code, datasets, model versions, individual contributions, and AI assistance for the final report.

## Course milestones

| Deliverable | Deadline |
| --- | --- |
| Confirmed proposal | 1 November 2026 |
| Final report, code, and supplementary material | 18 December 2026 |
| Presentation | 18–25 December 2026 |

Refer to the course LMS for submission times and any updates.
