# Zara pilot collection

Snapshot: 27 October 2026. This is a collection pilot, before manual region annotation or training.

## Included files

- `data/raw/zara/scraped_products.csv`: 266 product/photo records across six garment classes.
- `data/raw/images/zara/`: 266 RGB JPEGs, maximum long edge 512 pixels, about 3.6 MiB total.
- `data/annotations/labels.csv`: the shared annotation table, including 3,724 Zara feature rows. It also contains older H&M rows; filter by the Zara source-table photo IDs for this pilot.
- `reports/zara_pilot_audit.json`: offline structural validation results.

Photos are Zara product images. The source table retains the original product and image URLs for attribution and traceability; inclusion does not claim ownership or grant rights to reuse the photographs. Browser profiles, cookies, credentials, cached HTML, rejected photos and temporary exports are not included.

## Collection rules

Each article code is counted once across listing sections and garment classes. Different colors of the same article are not extra products. The selected View 3 listing image is checked against the article and color on its product page. Editorial banners, multipacks and matching full outfits are excluded. Upper garments can include the occasional product-specific model photo; presentation and image view remain unreviewed.

The target is 25 women's and 25 men's products per class. Trousers, T-shirts, shirts, sweaters and sweatshirts each reached 50. Sweatpants reached 4 women's and 12 men's eligible distinct articles; the smaller result is intentional. Soft wide trousers remain trousers unless explicit product evidence supports sweatpants. Cardigans and knit vests are excluded from sweaters. Blouses are excluded from shirts. Hoodies and zip-up sweatshirts are included in sweatshirts; jackets and coats are excluded.

## Label readiness

All scraped labels need human review. Of the 3,724 Zara rows, 3,723 are `unreviewed` and one is `needs_review`. None is human-verified. The sleeve-length row for `zara_04424711_60c9587d3c` is unknown and needs review because the title and description disagree on sleeve length.

Each photo currently has 14 feature rows. Coordinates are `null`; color regions and RGB priorities, fabric/neckline/pattern regions, image view and presentation need manual annotation. Missing source values remain `unknown`. Material composition is optional source metadata, and can be unavailable even when the product has a description. Fit is source-derived and does not require a region.

Review labels before preparing train/validation/test sets. All images and colors of one product must stay in the same split. Exact image hashes are unique in this pilot; this does not establish that visually similar products are unrelated. Check near-duplicates when preparing splits.

## Run and check

From the repository root, with Python dependencies installed:

```sh
pip install -r requirements.txt
python -m src.scrapers.validate_zara
python -m unittest discover -s tests -v
python -m src.scrapers --source zara --garment-type sweatshirt --max-products 50 --allow-partial --prefill-labels
```

The 33 Zara and shared-helper tests passed against a separate copy of the files prepared for this update.

The offline validator checks local image integrity and dimensions, unique IDs and image hashes, source links, material totals, feature coverage and annotation structure. It does not certify visual labels. The collection command uses installed Google Chrome through Playwright. Access denials and rate limits stop collection. No proxy or anti-bot bypass is required by the Zara browser workflow.

`--max-products` is an even total across both genders; it defaults to 50. `--allow-partial` keeps eligible products and continues to the other gender when one catalog has too few. Existing valid products are reused rather than downloaded again. Local checkpoints in `data/interim/` record per-class progress; a fresh clone can inspect all bundled photos without running the scraper.

The 512-pixel images preserve aspect ratio and are not cropped. Training-time resizing, normalization and augmentation still belong in the model input pipeline. Transform region coordinates whenever applying a geometric transform.
