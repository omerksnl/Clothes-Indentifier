# Mango collection

Collect the configured adult women's and men's catalogues:

```bash
python -m src.scrapers.mango
```

There is no product cap by default. The collector follows Mango's public
catalogue pagination, then reads each product's public page. It uses the same
catalogue endpoint exposed by the storefront; it does not treat the first eight
rendered cards as a complete category.

Optional settings:

```bash
python -m src.scrapers.mango --workers 8
python -m src.scrapers.mango --gender women --max-products 50
python -m src.scrapers.mango --no-images
python -m src.scrapers.mango --max-images 0
python -m src.scrapers.mango --retry-images
```

`--max-products` limits candidate models, so exclusions can produce fewer
accepted products. `--max-images` defaults to four general gallery images per
model; zero collects all eligible general images. Explicit close-ups are
excluded. A modelsiz/900 asset is prioritised when available, without assuming
its presentation or view from its numeric code. Downloaded JPEGs retain their
aspect ratio and have a maximum edge of 512 px. There is no crop or upscaling.

The default four workers can be changed to 1–8. Each worker waits one second
before a network request (`--delay`). Access-denied/rate-limit responses are
recorded as failures rather than bypassed.

## Files

| Location | Contents |
| --- | --- |
| `data/raw/mango/scraped_products.csv` | One row per product model; retailer attributes in the existing English vocabulary. |
| `data/raw/mango/photos.csv` | Photo IDs, product join, URLs, local paths, dimensions, source alt text, tentative view/presentation and download state. |
| `data/raw/mango/source_metadata.json` | Names, gender, selected colour, description evidence, composition sections, category provenance and full source gallery. Audit material, not direct training labels. |
| `data/raw/mango/collection_report.json` | Catalogue/page coverage, accepted counts, exclusions and failures. |
| `data/raw/images/mango/` | Downloaded compact JPEGs. |
| `.cache/mango/responses/` | Public HTML/JSON responses for resuming without fetching pages again. |

Repeated categories and colour variants are deduplicated by Mango reference.
One colour is selected per model, and its description, composition and images
stay together. Different views remain separate photos of that same model.
Future train/validation/test splits must keep those photos together.
Different gallery URLs that download to identical bytes are merged within the
same product; alias IDs are recorded in the collection report. Images shared
across different product references are left for review rather than deleting
product records automatically.

Rerun the same command to reuse cached pages and existing images and retry
missing downloads. `--refresh` refreshes page/catalogue responses; it does not
delete previously collected products. Small/gender-specific runs merge into
the brand tables. A link-only run preserves existing downloaded image paths.
Previously collected extra views are retained when changing the image limit;
the limit applies to the photos selected in that run. Use `--prune-views` to
remove older extra photo rows for the products processed in that run; original
source gallery links and local image files remain available for recovery.
`--retry-images` downloads
only missing photos, without rebuilding product metadata or catalogue lists.
CSV/JSON checkpoints use atomic replacement. An interrupted run can leave a
few image files ahead of the latest CSV checkpoint; rerunning recovers them.

## Labels and scope

The collector never edits human labels, AI labels, Label Studio or
`data/combined/`. New data stays **scraped and unreviewed** until reviewed and
explicitly added to the labeling/training workflow.

The six target classes remain `tshirt`, `shirt`, `trousers`, `sweatpants`,
`sweater` and `sweatshirt`. Product names decide the preliminary class, not the
category containing them. Blouses, cardigans, dresses, skirts, shorts and packs
are excluded. Jeans belong to trousers. A jogger cut or elastic waist alone does
not establish sweatpants: flannel, satin and other trouser joggers stay trousers.
The approved women's trousers catalogue is also searched for explicit sweatpants;
a dedicated women's sweatpants catalogue has not been verified. A missing class
is reported rather than filled with loosely related products.

Scraped colours are retailer colour names, not measured image RGB or ranked
colour-area labels. Fabric appearance is a source-derived suggestion, not a
visual ground truth. Partial/mixed composition text that does not yield a complete
100% main-fabric list stays `unknown`; all original sections remain in the audit
metadata. Missing information stays unknown. Lower garments' neckline, collar,
sleeve and hood are not applicable; upper garments' leg shape is not applicable.

Only explicit source alt text supplies tentative front/back/side or presentation
hints. Generic “general view”, a white background, and gallery order do not prove
these labels. All photo hints require review. A person-worn outfit may contain
several garments; `target_bbox` remains null until the intended garment is marked.

## Configured links

| Class | Women | Men |
| --- | --- | --- |
| T-shirt | [T-shirts](https://shop.mango.com/tr/tr/c/kadin/tisort/8e23bdfb) | [T-shirts](https://shop.mango.com/tr/tr/c/erkek/tisort/05a59413) |
| Shirt | [Shirts](https://shop.mango.com/tr/tr/c/kadin/gomlekler-ve-bluzlar/gomlek/f738c04a) | [Shirts](https://shop.mango.com/tr/tr/c/erkek/gomlek/85ceefeb) |
| Sweater | [Sweaters](https://shop.mango.com/tr/tr/c/kadin/kazaklar-ve-h%C4%B1rkalar/kazak/b4bc95e0) | [Sweaters](https://shop.mango.com/tr/tr/c/erkek/h%C4%B1rka-ve-kazak/kazak/6f7ace43) |
| Sweatshirt | [Sweatshirts](https://shop.mango.com/tr/tr/c/kadin/kazaklar-ve-h%C4%B1rkalar/sweatshirtler/6a947b5e) | [Sweatshirts](https://shop.mango.com/tr/tr/c/erkek/sweatshirt/f0789c5b) |
| Trousers | [Trousers](https://shop.mango.com/tr/tr/c/kadin/pantolon/0bf28b3b), [Jeans](https://shop.mango.com/tr/tr/c/kadin/jean/164d8c42) | [Trousers](https://shop.mango.com/tr/tr/c/erkek/pantolon/b126cc9c), [Jeans](https://shop.mango.com/tr/tr/c/erkek/jean/2402cc2c) |
| Sweatpants candidates | Above trousers catalogue | [Jogger trousers](https://shop.mango.com/tr/tr/c/erkek/pantolon/jogger-tarz/5faaf818) |

The collected Mango product/photo tables, audit JSON and compact JPEGs are
approved for this repository. Response caches and archived unused images remain
local. Do not bulk-add unrelated exports or credentials.
