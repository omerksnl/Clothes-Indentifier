# CS423 — Clothing Attribute Recognition

A computer vision course project for recognizing clothing types and visual attributes from product photos, with a web demo planned for the final presentation.

**Course:** CS423 Computer Vision, Fall 2026<br>
**Track:** A — Application<br>
**Repository:** https://github.com/omerksnl/Clothes-Indentifier<br>
**Status:** Zara pilot collection and source-label prefilling are implemented. Manual region annotation, training, evaluation, and the web demo are next.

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

## Team annotation notebook

For automated annotation of the fixed six-class, 600-product round, use
[OpenAI Labeling in Colab](https://colab.research.google.com/github/omerksnl/Clothes-Indentifier/blob/main/notebooks/OpenAI_Labeling_Colab.ipynb).
It uses the current team rules, keeps AI deliveries separate, resumes saved Batch
jobs from Drive, and reports token usage and derived cost. See
[the OpenAI annotation guide](docs/openai_labeling.md). Preparation is offline;
the notebook's submission cell starts the paid API work.

[Open Label Studio in Google Colab](https://colab.research.google.com/github/omerksnl/Clothes-Indentifier/blob/main/notebooks/Label_Studio_Colab.ipynb). Works in a browser on macOS and Windows; a CPU runtime is enough. For the private repository, add a Colab Secret named `GITHUB_TOKEN` with repository read access, or use the hidden prompt in the first cell. One person starts the notebook; the team joins the same Label Studio instance and reviews all products in a shared project. Review scraped suggestions, draw feature/color regions, and export a handoff ZIP. Progress is backed up to private Drive every minute. A temporary shared-login password is generated on every server launch, so no personal password needs to be shared. A free ngrok account/token is needed for the Colab labeling page.

Upload the extracted `labels.csv`, `scrape_corrections.csv` and `manifest.json` into `data/annotations/submissions/shared/<handoff>/`. The source CSV stays unchanged until the owner applies verified corrections with `python -m src.annotation.merge <handoff-folder> --apply` (omit `--apply` for a dry run). See [the annotation guide](docs/annotation.md) for the full workflow.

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
├── src/                 # Scrapers, annotation helpers and validation
├── notebooks/           # Pilot experiments
├── data/
│   ├── raw/             # Brand CSVs and tracked Zara pilot photos
│   ├── interim/         # Working data; ignored
│   ├── annotations/     # Tracked labels.csv; other exports ignored
│   ├── processed/       # Training-ready data; ignored
│   └── manifests/       # Split and data manifests; ignored
├── models/              # Weights and checkpoints; ignored
├── reports/             # Report, presentation, and selected results
└── docs/                # Data specification and example workbook
```

### Current Zara pilot — 27 October 2026

| Garment | Women | Men | Products / photos |
| --- | ---: | ---: | ---: |
| Trousers | 25 | 25 | 50 |
| T-shirts | 25 | 25 | 50 |
| Shirts | 25 | 25 | 50 |
| Sweaters | 25 | 25 | 50 |
| Sweatshirts | 25 | 25 | 50 |
| Sweatpants | 4 | 12 | 16 |
| **Total** | **129** | **137** | **266** |

The repository includes all 266 pilot JPEGs (about 3.6 MiB), their Zara source table, and 3,724 linked feature rows in the shared label table. These are source-prefilled labels, not verified training ground truth. Regions, RGB color priorities, image view and presentation still need manual review. Missing descriptions or composition stay `unknown`; no material is guessed from the photo. The existing H&M records have no downloaded photos and are not part of this usable Zara pilot.

Sweatpants remain below 25 per gender because only eligible distinct articles were accepted. Different colors of one article and products repeated across sections do not fill extra slots. Soft wide trousers are not classified as sweatpants from an elastic waist alone.

See [the pilot notes](docs/zara_pilot.md) for validation results and limitations.

### Zara collection pilots

```sh
pip install -r requirements.txt
python -m src.scrapers --source zara --garment-type trousers --max-products 50 --prefill-labels
python -m src.scrapers --source zara --garment-type tshirt --max-products 50 --prefill-labels
python -m src.scrapers --source zara --garment-type shirt --max-products 50 --prefill-labels
python -m src.scrapers --source zara --garment-type sweater --max-products 50 --prefill-labels
python -m src.scrapers --source zara --garment-type sweatshirt --max-products 50 --allow-partial --prefill-labels
python -m src.scrapers --source zara --garment-type sweatpants --max-products 50 --allow-partial --prefill-labels
```

Use an installed Google Chrome. The scraper opens a separate local profile in `.cache/zara-browser/`, switches the selected men's and women's listings to **View 3**, and downloads one single-garment listing photo per distinct article. It checks the article and color against the matching product page before extracting attributes. Multiple colors of the same article do not count as distinct products.

Each garment collection defaults to **50 products: 25 women's and 25 men's**. Change the even-numbered `--max-products` argument when ready; the default stays 50. Use `--allow-partial` to save the available eligible articles and continue to the other gender when a category has fewer products. Do not fill shortages with extra colors or unrelated garments. The target includes previously collected products, so increasing it reuses completed downloads. `trousers` includes jeans; leggings, shorts, jumpsuits and sweatpants are excluded. `tshirt` uses the supplied men's/women's T-shirt pages and excludes multipacks, `tshirt-paketi` links, numbered packs and editorial cards. Product names and descriptions are checked again before saving. `shirt` collects actual shirts, excluding blouses, tops, shirt dresses and shirt jackets. For women it uses the SHIRT section, with the WHITE section as a deduplicated fallback; all shirt colors are allowed. Zara's SHIRT family alone is not sufficient because it includes blouses. Neckline, collar and sleeve length come from explicit product descriptions; leg shape is not applicable to upper garments. `sweatshirt` checks the main sweatshirt sections, with deduplicated hoodie sections as fallbacks; matching bottoms, full sets, jackets, coats and sweaters are excluded. `sweater` requires an actual sweater name and excludes cardigans, vests, knit T-shirts and dresses. `sweatpants` checks jogger listings and suitable trouser candidates; an elastic waist and soft fabric alone are not sufficient. Wide soft trousers remain `trousers`. Explicit sweatpants, tracksuit-pants metadata, or fleece/terry joggers and cuffed bottoms provide positive evidence. An article already collected under another category is skipped before its detail page is fetched. Failed downloads do not count. `--max-products 2` is a one-per-category smoke test; `--no-images` is metadata-only and does not establish successful photo collection.

Photos go to `data/raw/images/zara/`. Each retailer has exactly one source table: `data/raw/zara/scraped_products.csv`, `data/raw/hm/scraped_products.csv`, and so on. Collection merges into that retailer's table; no combined or pilot CSV copies are generated. `data/interim/zara_<garment_type>_pilot_50.json` records progress and the men's/women's split after every product. Garment-specific checkpoints keep an existing trouser run separate from a T-shirt run. Rerunning reuses successfully downloaded photos that pass file validation; this does not mark their labels as human-verified. Product HTML used for extraction is cached locally under `.cache/zara-pages/` for checking source attributes.

Stored Zara photos are RGB JPEGs with a maximum long edge of 512 pixels (quality 90), preserving aspect ratio without cropping or upscaling. The current portrait photos are 341×512. Downloads request a smaller CDN image and also enforce the size locally because the CDN may return a larger rendition. Reruns also prepare already-downloaded photos, without recompressing images that are already prepared.

Model-specific input sizing (for example 224×224), normalization and training augmentation belong in the training loader. Percentage coordinates remain valid for this proportional resize; any later crop or padding must also transform region annotations.

CSV and label files are replaced atomically after complete writes. Each product is checkpointed; the larger CSV/label files flush every 10 successful products and when a run exits, including on failure. With `--prefill-labels`, interrupted runs also retain partial labels. Listing scrolls toward the requested target and stops when the catalog is exhausted; incomplete quotas are reported as incomplete.

Scraped fields, including `scraped_leg_shape`, prefill unreviewed labels. A local `.prefill.json` sidecar records automatic source seeds, allowing future source corrections to update untouched seeds while preserving manual changes, regions and reviewed statuses. Color names remain source metadata; RGB priorities, regions, view and presentation need manual annotation. No boxes or view labels are guessed from listing layout. Access denials and rate limits stop collection; incomplete quotas are reported as incomplete.

Run parser and quota tests with `python -m unittest discover -s tests -v`. Check the bundled data offline with `python -m src.scrapers.validate_zara`. A fresh clone includes the pilot photos; no scraping is needed to inspect them.

### Data file locations

| File or folder | Contents |
| --- | --- |
| `data/raw/<source>/scraped_products.csv` | Collected attributes for one retailer, one row per photo |
| `data/raw/images/` | Downloaded photos; use `photo_id` in filenames |
| `data/annotations/labels.csv` | Prefilled and reviewed feature/region labels |
| `data/processed/training_data.csv` | Derived long-format training records, one feature/region per row |
| `data/manifests/splits.csv` | Photo/product mapping to train, validation, or test |

Store `image_path` relative to the repository root, for example `data/raw/images/zara/<photo_id>.jpg`. The brand source tables, shared label table, training table and split manifest are tracked; the Zara pilot JPEGs are also tracked. Other brand images, caches and bulk exports remain ignored. JSON values inside CSV cells must be properly CSV-quoted. Do not overwrite source records when generating processed training data.

## Pilot model training

Open [Pilot Training in Colab](https://colab.research.google.com/github/omerksnl/Clothes-Indentifier/blob/main/notebooks/Pilot_Training_Colab.ipynb)
and select a GPU runtime. Use the existing private-repo GitHub token in Colab
Secrets. The notebook fine-tunes ImageNet-pretrained EfficientNetV2-S on
`data/combined/` for categorical attributes, multilabel decoration and ranked RGB
colors. It saves checkpoints, predictions and metrics to the host's Drive.

The default split contains 232 training products (73 human and 159 AI), 17 human
validation products and 17 human test products. Product IDs and exact image
duplicates stay in one split. Evaluation uses only verified human feature labels.
Unknown, invisible, inapplicable and conflicting targets are masked. AI training
labels have weight 0.35. Missing verified test classes and attributes are listed
in the coverage report. In particular, the current human test set cannot measure
shirt or sweater recognition. This pilot predicts image-level attributes and RGB
colors. Region boxes are displayed for inspection. Fit and material composition
are product metadata. Photo angle and presentation are photo metadata. These
metadata fields are excluded from the visual CNN heads in the current schema.
Single-class validation heads are reported separately and do not contribute to
checkpoint selection.

The notebook includes learning curves, per-attribute metrics, a garment confusion
matrix, photo upload inference and a results ZIP. Keep the same run name/settings
to resume, or choose a new run name for a human-only comparison. Local dependencies
are listed in `requirements-training.txt`.

The current product/photo/attribute/region tables and the labeling method are
documented in [the data guide](docs/data_labeling.md). The original pilot-v1
combined tables are archived in `data/snapshots/pilot_v1/`. Current photo metadata
uses the separate `product_only`, `flat_lay`, `hanger`, `model` and `mannequin`
presentation values. Human and AI origins remain available for every annotation.

## Working conventions

LC Waikiki collection is available with `python -m src.scrapers.lcw --workers 8`.
It covers all six adult categories for women and men, collects first-party seller
products, and keeps up to four compact photo alternatives per model. See
[the LCW collection guide](docs/lcw_scraping.md).

Mango collection is available with `python -m src.scrapers.mango` (all configured
women's and men's categories, no product cap). It writes separate brand product
and photo tables without changing existing labels or combined training data.
See [the Mango collection guide](docs/mango_scraping.md) for links, resumable
collection, image sizing and review requirements.

- Keep label names and project documentation in English.
- Commit code, documentation, the agreed CSV tables, and small approved examples. The Zara pilot, Mango and LC Waikiki collection JPEGs are approved for this repository; keep other bulk exports, model weights, credentials, browser profiles and temporary outputs out of Git.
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
