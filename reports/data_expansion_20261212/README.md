> Follow-up: visual AI cross-review is complete; see [current review](../../data/inceleme/ai_cross_review_20261212/README.md). The first-pass record below is historical.

# Completed visual annotation — round 20261212

All 1,800 selected photos have a recorded outcome: 1799 visually AI-annotated,
1 excluded with reasons, zero pending annotation. The shared total is now
10,800 selections: 10774 labeled and 26 excluded.
Independent peer review of this new round is pending; no human verification is claimed. All three owner packages were processed by Codex AI workers in this task; owner names identify assignment, not human annotation. The 150 recorded contact sheets are listed in [visual_inspection_evidence.json](visual_inspection_evidence.json).

See [annotation_summary.json](annotation_summary.json), [annotation_coverage.csv](annotation_coverage.csv),
and [annotation_verification.json](annotation_verification.json). Existing shared rows,
historical initial deliveries and old per-photo review evidence were preserved.
The selected photos stayed unchanged. First AI delivery CSVs are under each
`data/etiketli/OWNER/ai_labels_20261212.csv`; the new selection slice is `3000:3600`.
Completed pending packages were removed after integration checks. Their original
source snapshots remain available in Git commit `451b373fd`.

## Historical preparation record

The remaining text describes the state before annotation; its pending counts are historical.

## Targeted selection — 12 December 2026

Prepared 1,800 previously unused products from the existing 17,000-product raw pool, with 600 standalone pending tasks for each teammate. No new scraping, training, GPU inference, or paid API requests were needed.

The existing shared set remains 9,000 selections: 8,975 labeled photos and 25 exclusions. The new round brings total reserved products to 10,800; it does **not** bring labeled photos to 10,775 yet. Existing personal views still contain their previous 3,000 selections.

## Training-only coverage

The existing split has 8,383 training IDs. Current labels remain available for 8,375 of those IDs because eight training photos were subsequently excluded. Counts below use only those current training labels. The archived training snapshot and fixed 300-validation/300-test split were not changed. Validation/test reference labels and prediction errors did not guide selection.

| Source selection type | Current training visual labels | New source-type selections | Ömer | Bora | Emir |
| --- | ---: | ---: | ---: | ---: | ---: |
| tshirt | 1568 | 305 | 102 | 102 | 101 |
| shirt | 1586 | 302 | 101 | 100 | 101 |
| trousers | 1598 | 300 | 100 | 100 | 100 |
| sweatpants | 796 | 235 | 78 | 78 | 79 |
| sweater | 1377 | 334 | 111 | 112 | 111 |
| sweatshirt | 1438 | 324 | 108 | 108 | 108 |

Current training visual labels and new retailer source types are different evidence. Annotation may change the new type counts; labels must not be forced to meet quotas. Gender quotas are soft: the selected source metadata counts 1,157 women / 643 men. Coverage and available stock took priority over a 50/50 requirement.

## Rare attributes targeted

Selection favors source hints for visual classes with fewer than 200 training examples, with diminishing returns and source/gender diversity. These hints come from structured scraped fields and product-name keywords. They are **not confirmed additions** or new labels. Inverse-coverage allocation also gives the scarce sweatpants pool priority.

| Feature / value | Current training labels | Selected source hints, unverified |
| --- | ---: | ---: |
| collar_shape / shawl_collar | 7 | 8 |
| neckline_shape / square | 7 | 3 |
| neckline_shape / scoop_u | 17 | 25 |
| collar_shape / turtleneck | 44 | 120 |
| pattern / polka_dot | 30 | 18 |
| fabric_appearance / velvet_like | 29 | 18 |
| fabric_appearance / leather_like | 7 | 6 |
| fabric_appearance / fleece_fuzzy | 43 | 33 |
| fabric_appearance / terry | 2 | 1 |
| sleeve_length / three_quarter | 72 | 8 |
| leg_shape / barrel | 54 | 42 |
| pleats / present | 148 | 79 |

The eligible unused pool initially contained 7,710 products. Forty-four candidates were removed for overlapping galleries or product families, and one further candidate was rejected after selected-image family/perceptual grouping. Final quotas include 235 sweatpants; a new 300-product sweatpants quota was not imposed on insufficient stock.

## Photo preparation and duplicate checks

A 30-product preparation sample across five sources compared selected and gallery-tail views. Eight clearer product-only alternatives were promoted to the selected photo. The decisions and two source-target caveats are recorded in [visual_preparation_sample.csv](visual_preparation_sample.csv). This is a small preparation check, not completed annotation or a complete visual audit.

The sample also contained back views, close-ups and person-worn images. A gallery-tail image is not automatically a flat lay. All downloaded gallery references are retained, but alternatives are not additional labeled samples; this round makes no 50/50 presentation claim. Annotators should inspect the actual target garment, record its presentation visually, and take colors from the garment rather than its background.

No new selection overlaps an existing product, reserved gallery SHA256, or another selected product/gallery. The final selected images also passed existing family grouping and pHash candidate checks followed by close RGB-pixel agreement against all existing selected photos and each other. These checks do not establish that every visually similar product or alternate near-duplicate has been found. Every selected/alternative file is already tracked in the repository.

## Handoff

- [Ömer](../../data/etiketli/omer/): 600 new tasks.
- [Bora](../../data/etiketli/bora/): 600 new tasks.
- [Emir](../../data/etiketli/emir/): 600 new tasks.

Use each pending folder’s `selection.csv` to identify scope. The new IDs have not been appended to the shared labeled tables or personal views. Do not assume a new `3000:3600` range exists there. Preserve previous annotations, initial AI deliveries, and valid AI cross-review fingerprints.

Source predictions remain `retailer-seed-unreviewed`; annotation status remains pending. Save each new initial AI delivery as `ai_labels_20261212.csv`. Then cross-review Ömer → Bora → Emir → Ömer. Integrate the verified delivery into the shared tables and synchronize the corresponding personal view when that work is actually complete. Do not replace existing labels with retailer seeds or mark this entire round reviewed in advance.

## Reproduction and evidence

The reusable selector is `src/annotation/targeted_batch.py`; it accepts `--split`, `--round YYYYMMDD`, and `--seed`. It requires the existing split artifact and refuses to overwrite an existing pending round. The selection run used seed 20261212 and the split SHA256 recorded in [allocation.json](allocation.json). The eight manual primary-photo choices are recorded separately in the visual sample file.

- [training_coverage.csv](training_coverage.csv): all modeled discrete vocabulary values, including zero counts.
- [selection_hints.csv](selection_hints.csv): source hints linked to final selected photo IDs.
- [allocation.json](allocation.json): source/type/gender counts, task signatures, and original shared-file hashes.
- [verification.json](verification.json): completed checks after the visual primary-photo changes.

Task and selection hashes use UTF-8 bytes with LF newlines so Windows and Colab agree. Original shared selection, labels, index, manifest and review status were checked unchanged. Data coverage is not evidence of improved model performance; measure any gain after visual labeling and a controlled experiment.
