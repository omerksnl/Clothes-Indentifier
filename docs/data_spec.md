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
