# Additional retailer collection — 2026-12-09

Goal: at least 3,000 new adult garment models, with a maximum total raw pool of
17,000 products. The initial raw pool contains 9,649 products. Sweatpants,
sweaters and sweatshirts have priority. Colours, sizes and alternative photos
do not count as additional models.

## Live source checks

These are normal HTTP attempts from the collection environment on this date,
not claims that a blocked shop is inaccessible to every browser or network.

| Retailer | Entry point | Result |
| --- | --- | --- |
| Koton | https://www.koton.com/ | HTTP 200; listings, real pagination, selected-colour galleries and image download work |
| DeFacto | https://www.defacto.com.tr/ | HTTP 200; listings, real pagination and image download work |
| Loft | https://www.loft.com.tr/ | HTTP 200; listings, public product schemas and image download work |
| Mavi | https://www.mavi.com/ | HTTP 403; stopped |
| Colin's | https://www.colins.com.tr/ | HTTP 429; stopped |
| Oxxo | https://www.oxxo.com.tr/ | HTTP 403; stopped |
| LTB | https://www.ltbjeans.com/ | HTTP 403; stopped |
| Pull&Bear | https://www.pullandbear.com/tr/ | HTTP 403; stopped |
| Bershka | https://www.bershka.com/tr/ | HTTP 403; stopped |
| H&M | https://www2.hm.com/tr_tr/index.html | HTTP 403; stopped |

Only the three working sources were collected. No proxy, challenge bypass,
account, paid API, annotation job or training run was used. Existing user changes
to the H&M scraper were not used or edited.

## Photo coverage

The requested preference is one model-worn image plus one flat lay when available.
The visual pilot found both in Koton and DeFacto. Koton's listing exposes only its
first model images, so its full selected-colour product gallery is also read.
For galleries longer than four images, the first image and three tail images
are retained to include product-only alternatives. DeFacto's full product
gallery is also read because some flat lays follow the first four listing
images. Loft's pilot contains model
images and a fabric close-up; a flat lay is not invented when absent.

Up to four alternatives are saved per model. This is a collection preference,
not an automatic presentation label. Every new photo remains unreviewed, with
unknown view/presentation. Gallery position and background colour do not prove
flat lay; hanger and ghost-mannequin shots must be distinguished in later review.

## Reproducibility and results

Collector and verification commands: [collection notes](../docs/retail_expansion.md).
Per-source counts, category/page coverage, source failures, gallery provenance
and image validation are recorded in `data/raw/BRAND/collection_report.json`.
Collection and gallery refresh have finished. The initial 9,649-product pool
plus **7,351 new source model codes** now totals **17,000 raw products**.

| Source | New models | Downloaded photos |
| --- | ---: | ---: |
| Koton | 4,750 | 18,283 |
| DeFacto | 1,872 | 7,304 |
| Loft | 729 | 2,861 |
| Total | **7,351** | **28,448** |

New tentative classes: **540 sweatpants, 1,440 sweaters, 1,397 sweatshirts,
3,401 T-shirts and 573 shirts**. No new trousers were needed to fill the cap;
existing trousers were plentiful. There are 5,070 women's and 2,281 men's
source models; stock was not forced into equal class/gender quotas.

All 28,448 active images passed decoding, RGB/JPEG dimensions, path/hash,
product/photo join and vocabulary validation; zero pending images and zero
products without photos. Active image files total 757,536,551 bytes. Superseded
temporary/unused files from gallery repair were removed. Source failures remain
in historical logs; they do not represent missing active image rows.

Ten additional models (39 photos) were visually sampled across sources and
available rare-type/gender groups. Not every shop/product supplies both views:
some galleries contain only worn views, only flat lays, or texture close-ups.
The post-refresh `defacto_j0197ax` model/flat-lay pair was also visually checked.
No overall verified-pair coverage is claimed, and no presentation labels were
inferred from gallery order. All data remains scraped and unreviewed.

Shared frames are reported for future split grouping. Koton has one pair of
different source model codes with identical full galleries; it remains visible
in the validation report rather than being silently counted as independent
visual evidence. Source-code uniqueness does not imply all frames are unique.
Loft catalogue coverage is partial because repeated server errors stopped that
host. Other source catalogues supplied enough candidates to meet the total cap.

Old raw sources, existing annotations, training splits and API caches were not
modified. This was AI-assisted collector development and visual sampling;
there was no model training, paid API use or human-verification claim.
