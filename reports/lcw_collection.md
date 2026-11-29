# LC Waikiki collection — 29 November 2026

Collected **7,766 distinct retailer product references** and **30,805 photo records**, one selected colour and at most four alternatives per product. All 14 configured category links and 313 pages were covered, including grouped card options. Of 8,461 discovered references, 695 stayed outside the selected taxonomy.

| Preliminary class | Women | Men | Total |
| --- | ---: | ---: | ---: |
| tshirt | 485 | 870 | 1,355 |
| shirt | 633 | 796 | 1,429 |
| trousers | 1,226 | 1,088 | 2,314 |
| sweatpants | 310 | 293 | 603 |
| sweater | 498 | 367 | 865 |
| sweatshirt | 551 | 649 | 1,200 |
| **Total** | **3,703** | **4,063** | **7,766** |

## Integrity and evidence

- All 30,805 active files were decoded: RGB JPEG, maximum edge 512 px, recorded dimensions and SHA-256 hashes match. No missing downloads, orphan photos, invalid vocabulary values or same-product duplicate image bytes remain.
- Active images total 727,025,553 bytes (about 693 MiB). Six unused/older files were archived under `.cache/lcw/unused_images/`, not deleted.
- Product details were identity/seller/colour-verified for 7,748 references. For 18 genuine redirects/mismatches, original listing evidence and photos were retained and unverified attributes left unknown. These are detail fallbacks, not failed image downloads.
- Complete selected-colour main-fabric composition is available for 7,717 products. Layered/ambiguous or missing composition stays unknown; lining/belt materials are not mixed into main-fabric percentages.

These are **unreviewed retailer-derived attributes**, not human visual ground truth. Existing Zara/Mango tables, human/AI labels, combined training data and Label Studio were not changed.

## Shared photographs and review

There are 30,667 distinct image hashes. Across different product references, 137 groups contain 275 photo records with shared image bytes. Six such groups span different garment types; some are the same outfit photograph used for its top and trousers. Do not merge those garment targets or transfer labels between them. Prefer a single-product alternative or annotate the intended target bounding box.

Twenty-six pairs of references have identical selected gallery sets. Retailer fit/size metadata can differ (including plus-size listings), so these records were preserved with evidence rather than arbitrarily overwriting one product. Full shared-image/gallery groups are recorded in `collection_report.json`. Group identical hashes together when splitting the eventual labeled dataset; never let shared images leak across train/test.

Sweater vests, tank tops, shackets and knitted tunics remain outside the six-class mapping pending the optional team choice. Bodies, cardigans and packs are excluded. Hoodies are mapped to sweatshirt; formal suit trousers remain trousers. All rejected candidates and source caches are retained for a later explicit mapping change.

## Files

- `data/raw/lcw/scraped_products.csv`: product references and scraped attributes.
- `data/raw/lcw/photos.csv`: alternative photos linked to their products.
- `data/raw/lcw/source_metadata.json`: identity, raw properties, composition and gallery evidence.
- `data/raw/lcw/collection_report.json`: coverage, exclusions, detail issues, aliases and validation.
- `data/raw/images/lcw/`: all active compact JPEGs.

Usage and resume instructions: [LCW collection guide](../docs/lcw_scraping.md). Source links and initial estimate: [LCW research](lcw_source_research.md).

## Attribute audit

A saved-source audit corrected 2,111 fields across 1,976 products: 1,725 fabric appearance mappings, 219 pattern mappings, 157 fibre-name normalizations, seven neckline values, one sleeve value and two hoodie class assignments. The two hoodies moved from shirt to sweatshirt. No product IDs, selected colours, photos or annotations changed.

Eight title/description disagreements remain recorded for review; incompatible neckline/sleeve/hood evidence is left unknown. All image asset references matched the selected product and colour. Full integrity validation passed after repair, and a second audit proposed zero changes. See the [per-field audit and review items](lcw_data_audit.json). These checks establish source consistency, not visual ground truth.
