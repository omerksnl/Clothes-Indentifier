# Mango collection — 29 November 2026

All 13 configured adult women's and men's category links were collected through
31 catalogue pages. Their 2,438 listed variants/category entries reduced to
1,789 distinct model references. Of these, 1,617 fit the fixed garment taxonomy;
172 were excluded. No collection failures or missing downloads remain.

| Preliminary garment class | Women | Men | Total |
| --- | ---: | ---: | ---: |
| T-shirt | 122 | 94 | 216 |
| Shirt | 100 | 182 | 282 |
| Trousers, including jeans | 515 | 264 | 779 |
| Sweatpants | 0 | 0 | 0 |
| Sweater | 217 | 78 | 295 |
| Sweatshirt | 9 | 36 | 45 |
| **Total** | **963** | **654** | **1,617** |

These are retailer-derived, unreviewed classes. Turkish garment nouns take
precedence over inconsistent English translations. Blouses, cardigans, body
suits, shorts and packs are excluded. A jogger silhouette alone is not treated
as sweatpants; none of these linked products could be assigned that class from
an explicit sweatpants name. This collection therefore does not balance all six
target classes, and it is not a new gold evaluation set.

There are **6,392 active photos**, with one selected colour and at most four
general views per product. All files were decoded and checked against their
recorded dimensions and SHA-256 hashes: RGB JPEG, maximum edge 512 px, no crop.
They total 127,844,601 bytes (about 122 MiB). No exact image duplicates remain,
including across different product references. Original gallery links remain in
source metadata. A total of 116 redundant/older local image files were moved to
`.cache/mango/unused_images/` for recovery rather than deleted.

Complete main-fabric composition was extracted for 1,565 products. The other
52 remain unknown; original composition sections are preserved. Photo view and
presentation hints require review, and RGB colour/region labels were not invented
from retailer colour names.

## Output and labeling

- `data/raw/mango/scraped_products.csv`: one product row per model.
- `data/raw/mango/photos.csv`: alternative photos joined by `product_id`.
- `data/raw/mango/source_metadata.json`: names, evidence and original galleries.
- `data/raw/mango/collection_report.json`: coverage, exclusions, aliases and checks.
- `data/raw/images/mango/`: the 6,392 active JPEGs.

Photos are grouped for a future choose-one-photo annotation step. A selected
photo's visual labels and regions must use its own `photo_id`; they must not be
broadcast to its alternatives. Source product attributes can remain shared.
The Label Studio interface, existing Zara data, human/AI labels and combined
training tables were not changed by this collection.

Usage, source links and resume settings: [Mango collection guide](../docs/mango_scraping.md).
