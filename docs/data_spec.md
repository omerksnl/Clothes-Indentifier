# Data specification

The dataset has two source-of-truth tables: collected product data and current feature annotations. The accompanying workbook illustrates both with mock records. JSON-valued CSV cells must be exported with proper CSV quoting.

## Collected product data

One row per photo. Required identifiers: `photo_id` and `product_id`. Prefix retailer-specific IDs when needed to avoid collisions.

| Column | Meaning |
| --- | --- |
| `photo_id` | Unique image identifier and join key |
| `product_id` | Product identifier shared across its photos |
| `source` | Retailer |
| `product_url` | Product-page URL |
| `image_url` | Selected image URL |
| `image_path` | Local image file |
| `scraped_type` | Category extracted from the source |
| `scraped_colors` | Source color names as a JSON list; not measured RGB |
| `scraped_neckline` | Stated neckline |
| `scraped_collar` | Stated collar structure |
| `scraped_sleeve` | Stated sleeve length |
| `scraped_pattern` | Stated surface pattern |
| `scraped_decoration` | Stated decorations as a JSON list |
| `scraped_hood` | Explicit hood information |
| `scraped_fit` | Fit from the source, including oversized where stated |
| `scraped_fabric` | Explicit fabric/texture description |
| `material_composition` | Optional JSON fiber/percentage list |
| `scraped_leg_shape` | Explicit leg/hem shape from the source; see `leg_shape` below |

Unavailable source information is `unknown`. A missing description never proves absence. Keep full descriptions out of the training input.

## Feature annotations

| Column | Meaning |
| --- | --- |
| `photo_id` | Links to the collected photo |
| `feature` | Attribute being described |
| `label` | Value, JSON list, or structured color value |
| `coords` | Geometry JSON or literal `null` |
| `status` | `unreviewed`, `ai_checked`, `verified`, `needs_review`, `rejected`, or `unknown` |

Scraped attributes prefill corresponding label rows with `status=unreviewed` and `coords=null`. The team checks and corrects them in Label Studio. Fit is source-derived; it does not require manual region labeling. Color RGB, visible regions, viewpoint, and presentation require image-based handling.

Update a prefilled row after review rather than retaining both snapshots as training records. Multiple visible regions, such as two sleeves, may produce multiple rows for the same photo and feature.

### Fixed categories

- Garment: `tshirt`, `shirt`, `trousers`, `sweatpants`, `sweater`, `sweatshirt`.
- View: `front`, `back`, `side`.
- Presentation: `flat_lay`, `hanger`, `model`.

`unknown` is available for all label features. See the workbook for the remaining attribute vocabularies.

### Trouser leg shape

`scraped_leg_shape` in the collected-photo table prefills `feature=leg_shape` in the label table. This feature applies to `trousers` and `sweatpants`; upper garments use `not_applicable` in the label table and `unknown` in the source field. Keep `fit` separate: an oversized garment does not necessarily have wide legs.

| Label | Meaning / explicit source wording |
| --- | --- |
| `straight` | Straight leg; düz paça |
| `tapered` | Narrows toward the ankle; daralan paça |
| `wide` | Wide leg; geniş / bol paça |
| `flared` | Widens toward the hem; ispanyol / çan paça, bootcut |
| `barrel` | Curved barrel silhouette; barrel / balon paça |
| `cuffed` | Elasticated or ribbed ankle opening; lastikli / ribanalı paça. A rolled hem alone does not qualify. |
| `other` | A clearly stated/visible shape outside these choices |
| `unknown` | No reliable shape established |
| `not_visible` | The relevant leg/hem is hidden in this photo |
| `not_applicable` | Upper garment; no trouser legs |

Use one primary label per annotated leg region. Prefer the most specific explicit source description; conflicting descriptions require `needs_review`. Do not infer shape from words about the waist, overall fit, or fabric. For example, an elastic waistband does not establish `cuffed`.

Prefill with `coords=null`, `status=unreviewed`. In Label Studio, correct the label and mark each visible leg separately with a rectangle or polygon when regional evidence is needed. Do not generate coordinates from descriptions. If a cropped image hides the relevant shape, use `not_visible` and `coords=null`. Existing rows without evidence are migrated to `unknown`, never guessed.

| Stage | Example |
| --- | --- |
| Source photo field | `scraped_leg_shape=wide` |
| Prefilled label | `photo_id,leg_shape,wide,null,unreviewed` |
| Training field | Existing long-format `feature=leg_shape`; `label=wide`; copy reviewed `coords` and the product split |

The label and training CSVs already store one feature per row, so they need no new columns. `splits.csv` remains `photo_id,product_id,split`; leg shape does not change split membership. The scrape CSV gains `scraped_leg_shape` at the end to preserve existing column positions. The scraper/export code must adopt this schema before collection resumes; this change updates tables and documentation only.

### Zara pilot collection plan

Use the single-garment listing photo from View 3 and match its product and color to the product page for useful attributes. Do not use model/editorial photos merely because they appear first. View 3 is a site display setting, not an `image_view` label. A plain background does not establish `flat_lay`; review `image_view` and `presentation` from the actual photo and keep `unknown` when uncertain. The existing presentation vocabulary stays `flat_lay`, `hanger`, `model`.

- Listing supplied for the pilot: [Zara TR women's trousers](https://www.zara.com/tr/tr/kadin-pantolonlar-l1335.html?v1=2420795).
- Attribute example: [Soft trousers](https://www.zara.com/tr/tr/soft-pantolon-p05067678.html?v1=584978363&v2=2420795). The page states a wide leg, which supports `wide`. Its elastic waistband does not establish an elasticated ankle.

The collection target remains 50 distinct products, 25 women's and 25 men's. The men's Zara listing and actual scraper behavior will be checked before collection. Keep previous H&M provenance unchanged; changing the pilot source does not turn existing records into Zara data. No Zara collection is claimed by this schema update.

### Missing values

- `unknown`: no reliable value has been established.
- `not_visible`: the relevant detail cannot be observed in this photo.
- `not_applicable`: the feature does not apply, such as a neckline for trousers.
- `none`, `absent`, and `collarless`: known values, not missing data.

Mask unknown, hidden, and inapplicable targets for the corresponding prediction head. `verified` describes human review; it does not turn a missing label into an observed class.

### Coordinates

Use percentages from 0 to 100, with the origin at the top-left of the original image.

| Shape | JSON |
| --- | --- |
| Rectangle | `{"type":"rectangle","bbox":[x,y,width,height]}` |
| Polygon | `{"type":"polygon","points":[[x,y],[x,y],[x,y]]}` |
| Point | `{"type":"point","point":[x,y]}` |
| Ellipse | `{"type":"ellipse","center":[x,y],"radii":[rx,ry]}` |

Rectangles and ellipses must stay within the image; polygons need at least three distinct vertices. Use `null` for labels that have no region. Coordinates are never inferred from scraped descriptions.

### Colors

Use at most three dominant colors per garment, ordered by area. A reviewed color label looks like `{"priority":1,"rgb":[230,190,40]}`. A source color name can seed an unreviewed row, but RGB and rank remain unknown until checked.

Points locate samples; they do not measure area. Rank colors manually or estimate coverage within a garment mask. Exclude background and skin, and merge similar shades. Color names in the scrape table are metadata; final visual color targets use RGB.

## Dataset preparation

Keep both tables intact. Generate experiment-specific training targets and split manifests separately. All views of a product stay together; check near-duplicates even across different product IDs. The spreadsheet is a specification, not a ready-to-import Label Studio configuration.
