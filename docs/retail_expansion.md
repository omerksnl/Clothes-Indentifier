# Supplemental collection

```powershell
.venv/Scripts/python.exe -m src.scrapers.retail_expansion --max-products 7351 --workers 12
```

The initial raw pool contains 9,649 product rows. The combined Koton, DeFacto and
Loft collection is capped at 7,351 models so the total stays at or below 17,000.
The cap counts products, not colours, sizes or gallery photos. The new collection
prioritizes sweatpants, sweaters and sweatshirts, followed by the other three
classes. It never modifies annotations, task assignments or training data.

Each source uses the existing `data/raw/BRAND/` product/photo/metadata/report
schema, with compact RGB JPEGs under `data/raw/images/BRAND/`. Base model codes
deduplicate colour/size variants. One selected colour's source context and full
gallery are retained. Adult women/men category URLs supply gender provenance;
the product name supplies the tentative class. Mixed category placement is not
a label. Packs, sets, children, sleepwear and unrelated garment types are skipped.

Koton and DeFacto use listing attributes and the full selected-colour product
gallery; Loft additionally reads the public product schema. Unfetched
material composition stays unknown. Retail colour names remain source evidence,
not measured RGB. All records remain scraped and unreviewed.

The preferred photo coverage is one model-worn view and one flat lay when the
retailer provides both. Up to four alternatives are downloaded: the first view
and gallery-tail alternatives. Visual pilot checks found both views in Koton and
DeFacto; the Loft pilot had model views and a texture close-up. Gallery order is
only a collection heuristic. It does not establish presentation, flat lay,
front/back or a verified pair; those labels remain unknown pending visual review.
No hanger or ghost-mannequin photo is automatically called flat lay.

Catalogue pages and sanitized product details are cached in
`.cache/retail_expansion/`. Repeated/empty listing pages terminate pagination.
Existing completed product rows are preserved on reruns. Source requests are
spaced by 0.3 seconds per host; CDN requests by 0.05 seconds. Access denial or
rate limiting stops further requests to that host. Five consecutive HTML server
errors stop page fetching; stale CDN image errors remain file-specific and do
not suppress unrelated valid images. Image reads time out after ten seconds.
No proxy/session evasion is
used. Interrupted runs can resume from caches and existing image files.

```powershell
.venv/Scripts/python.exe -m src.scrapers.validate_collection --brand koton
.venv/Scripts/python.exe -m src.scrapers.validate_collection --brand defacto
.venv/Scripts/python.exe -m src.scrapers.validate_collection --brand loft
```

Validation checks product/photo joins, vocabulary, image decoding, dimensions,
hashes and duplicate galleries. Shared frames remain visible for future split
grouping. It does not turn source guesses into annotations.

The completed collection adds 7,351 model codes and 28,448 photos, reaching
17,000 raw products. Results and limitations:
[source research](../reports/retail_source_research_20261209.md).

To refresh existing photo alternatives from the full selected-colour galleries:

```powershell
.venv/Scripts/python.exe -m src.scrapers.retail_expansion --brands defacto --max-products 7351 --refresh-galleries --workers 12
```
