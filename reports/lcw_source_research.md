# LC Waikiki source research — 29 November 2026

Mango collection was pushed to main as `6884010` before this research. No LCW images were downloaded and no LCW scraper was started.

## Scope and estimate

The six adult garment classes have both women and men category pages. The store also hosts third-party sellers. Start with supplier ID 1 (LC Waikiki); do not equate every brand on the platform with LC Waikiki.

The following are **planning estimates**, not a completed inventory: about **7,000–10,000 distinct usable models** across women and men, one colour per model. Different colours/photos do not count as different models. Estimates use first, second and fifth listing pages for each of the 12 main categories (36 pages), visible LC Waikiki facet counts, `ModelId` repetition and preliminary type exclusions. Sampling is not random; cross-page/cross-category duplication and gallery availability may reduce the final yield.

| Type | Women | Men | Estimated distinct usable models, combined |
| --- | --- | --- | ---: |
| tshirt | [Women](https://www.lcw.com/kadin-tisort-t-348) | [Men](https://www.lcw.com/erkek-tisort-t-345) | 1,200–1,700 |
| shirt | [Women](https://www.lcw.com/kadin-gomlek-t-176) | [Men](https://www.lcw.com/erkek-gomlek-t-158) | 1,300–1,900 |
| trousers | [Women](https://www.lcw.com/kadin-pantolon-t-263) | [Men](https://www.lcw.com/erkek-pantolon-t-260) | 1,700–2,500 |
| sweatpants | [Women](https://www.lcw.com/kadin-esofman-alti-t-3528) | [Men](https://www.lcw.com/erkek-esofman-alti-t-3527) | 500–800 |
| sweater | [Women](https://www.lcw.com/kadin-kazak-t-202) | [Men](https://www.lcw.com/erkek-kazak-t-199) | 1,000–1,600 |
| sweatshirt | [Women](https://www.lcw.com/kadin-sweatshirt-t-303) | [Men](https://www.lcw.com/erkek-sweatshirt-t-300) | 1,200–1,800 |


Jeans supplement (same trousers class): [women](https://www.lcw.com/kadin-jean-t-196), [men](https://www.lcw.com/erkek-jean-t-194). Of 96 sampled women jean models, 95 already appeared in the sampled trousers pages; do not sum these category counts. None of the 100 sampled men jean models appeared in the three sampled men trousers pages.

## Observed listing counts

Counts below are source-page counters including colour variants, not guaranteed unique models or cleaned product totals. Facets can be inconsistent with catalogue totals; for example the men jeans LCW facet showed 594 while the page total was 545. Do not use such counters as exact targets.

| Gender | Category | All sellers: displayed entries | LCW facet: displayed entries | Sampled LCW rows (pages 1,2,5) | Distinct sampled LCW models |
| --- | --- | ---: | ---: | ---: | ---: |
| women | tshirt | 3025 | 1542 | 286 | 191 |
| women | shirt | 1604 | 961 | 293 | 227 |
| women | trousers | 2986 | 1705 | 300 | 251 |
| women | jeans | 1132 | 720 | — | — |
| women | sweatpants | 986 | 581 | 221 | 138 |
| women | sweater | 1329 | 1177 | 346 | 233 |
| women | sweatshirt | 1641 | 908 | 301 | 218 |
| men | tshirt | 5077 | 1583 | 198 | 133 |
| men | shirt | 4251 | 1534 | 241 | 149 |
| men | trousers | 1814 | 1032 | 273 | 147 |
| men | jeans | 545 | 594 | — | — |
| men | sweatpants | 1184 | 571 | 209 | 124 |
| men | sweater | 2363 | 1281 | 273 | 172 |
| men | sweatshirt | 2655 | 1414 | 284 | 185 |


## Data quality and implementation notes

- Match the actual product type, not its category. T-shirt pages include bodysuits; knitwear includes cardigans and sweatshirts. Packs and unrelated garments must be excluded.
- Deduplicate by model/reference across category pages and colours, not by colour option ID. Keep the same product’s photos in the same split.
- Public listing hydration includes `catalogModel`, `CatalogList.Items`, `ModelId`, `OptionId`, supplier identity and multiple image URLs. Parse the JSON data; never execute embedded JavaScript.
- Product galleries include both worn and unworn images. Keep alternative photo IDs grouped by product for the planned choose-one-photo labeling step. Do not infer presentation/view from image order or filename.
- Three first-party product pages were checked. Structured main-fabric composition, fit and fabric fields are available in these examples; missing fields must still remain unknown.
- The listing exposes AI/mannequin flags, but all 11,828 sampled image entries had false values. These flags do not establish that a photo has no human model and must not become trusted presentation labels.
- The advertised legacy AJAX filter endpoint gave a different item count than full category-page hydration. Validate pagination/filter scope against the visible page before using it in a scraper.

Example with structured attributes: [striped women shirt](https://www.lcw.com/dik-yaka-cizgili-kadin-gomlek-pembe-o-5532685): main fabric 86% viscose / 14% polyamide, loose fit, dobby fabric. This is retailer evidence, not a human visual annotation.
