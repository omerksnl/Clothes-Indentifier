# LC Waikiki collection

```bash
python -m src.scrapers.lcw --workers 8
```

This collects all configured adult women's and men's categories, with no product
cap. The six classes are T-shirt, shirt, trousers (including jeans), sweatpants,
sweater and sweatshirt. Category links and the initial estimate are in
[the source research](../reports/lcw_source_research.md).

Only listing entries whose supplier ID is **1 (LC Waikiki)** are accepted. The
site's third-party marketplace products are excluded. Repeated colours and
categories are grouped by the retailer's base product reference, falling back
to its model ID when a base reference is unavailable. One colour is selected
deterministically from catalogue order. Body suits, blouses, cardigans and packs
are excluded; category placement alone never determines garment type.

The collector reads public category-page JSON and follows actual page indices.
It also inspects grouped card options: some jean cards contain distinct product
references that never appear as separate root cards. These are deduplicated by
base reference alongside the main entries.
It does not use the legacy AJAX endpoint whose count differed from the visible
page during research. Page coverage and failures are recorded. Public source data
is parsed as JSON/string literals; JavaScript is never executed.

## Product and photo records

| Path | Contents |
| --- | --- |
| `data/raw/lcw/scraped_products.csv` | One model, selected colour and source-derived attributes per row. |
| `data/raw/lcw/photos.csv` | Separate photo IDs joined by product ID; URL, path, dimensions, hash and review state. |
| `data/raw/lcw/source_metadata.json` | Retailer reference, selected option, category provenance, raw properties, composition sections and full gallery URLs. |
| `data/raw/lcw/collection_report.json` | Coverage, accepted/excluded counts, failures and duplicate image aliases. |
| `data/raw/images/lcw/` | Compact downloaded JPEGs. |
| `.cache/lcw/collection/` | Resumable sanitized catalogue/product snapshots. |

Product details must match the requested option ID, base reference and first-party
seller. If a detail page cannot be verified, listing evidence and gallery links
remain usable, and the missing fields remain unknown. Customer reviews/names,
recommendations, contact information and tracking code are not stored in these
product snapshots.

Main-fabric composition is parsed from the **selected colour's** fabric sections;
lining is kept separately in evidence and never mixed into the main percentages.
Only complete percentages summing to 100 are exported as composition. Retailer
colour names/hex codes do not become measured image RGB or ranked colour labels.

By default, up to four photo alternatives are collected per product. Where the
gallery contains an unworn-asset candidate it is included alongside other views;
a filename is not sufficient evidence for a view/presentation label. Generic
source mannequin flags are also not treated as trusted presentation labels.
Explicitly AI-generated images flagged in the listing are excluded when their
asset can be matched. View and presentation remain unknown and require review
unless a reliable later annotation supplies them.

Images use the storefront's padding resize path at 384×512 when available, then
are validated/prepared as RGB JPEG with maximum edge 512, preserving aspect ratio.
No crop is applied. Identical downloaded bytes within a model are deduplicated.
Photo IDs do not depend on CDN resize dimensions.

## Resume and optional limits

```bash
python -m src.scrapers.lcw --gender women --max-products 50
python -m src.scrapers.lcw --no-images
python -m src.scrapers.lcw --retry-images
python -m src.scrapers.lcw --only-uncollected
python -m src.scrapers.lcw --catalogue-only
python -m src.scrapers.lcw --refresh
python -m src.scrapers.validate_collection --brand lcw
```

The optional product cap applies to candidate models, including candidates later
excluded. The default has no cap. `--max-images 0` means all source gallery images;
the agreed default remains four. New runs reuse cached metadata and existing
images. A metadata-only run preserves existing download paths. Missing images can
be retried without refetching catalogues or product pages. Refresh changes source
snapshots; this is a cumulative collection, not a live stock mirror.
`--only-uncollected` processes references absent from the existing product table;
it is useful for a supplemental pass after a type-mapping update. Existing
records and their unresolved detail issues remain in the report.
Run validation after collection/repair has stopped writing: it decodes every
active image, checks RGB/JPEG dimensions, hashes, schema values, joins and image
limits, and records results in the collection report. It does not edit data
tables. Shared images across distinct models are reported for review/split
grouping rather than deleting product records automatically.

There are eight workers by default, configurable up to sixteen. HTML request
starts are spaced by at least 0.3 seconds globally; source pages have a 0.6 second
per-worker delay and static CDN images a 0.1 second delay by default.
Access-denied responses stop further requests to that host for the run; rate
limits respect Retry-After, and failures remain visible. No access restriction is
bypassed. Transient Windows/OneDrive replacement locks are retried. Table writes
are atomic; bulk collection checkpoints every 100 processed candidates, with
per-page/per-product metadata caches for recovery between checkpoints.

All records remain **scraped and unreviewed**. Existing Zara/Mango data, human/AI
labels, combined training files and the Label Studio interface are unchanged.
Alternative photos stay grouped for the planned choose-one-photo workflow:
visual labels and region coordinates must attach to the selected `photo_id`,
while product metadata stays shared. Keep all views of a product in one split.

## Audit saved attributes

```bash
python -m src.scrapers.audit_lcw
python -m src.scrapers.audit_lcw --apply
python -m src.scrapers.validate_collection --brand lcw
```

The first command previews changes in `reports/generated/lcw_audit_preview.json`.
`--apply` rebuilds raw product attributes from saved source evidence, backs up the
old CSV under `.cache/lcw/audit_backups/`, and records cell changes and source
disagreements in `reports/lcw_data_audit.json`. It does not fetch new pages or
change human/AI annotations. Validate again after applying changes.
