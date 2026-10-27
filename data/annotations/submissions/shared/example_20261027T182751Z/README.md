# Example review handoff

This is the first one-product export from the shared Label Studio project, kept as a workflow example. It is not a fully annotated reference dataset, and has not been applied to the canonical tables.

- Photo: `zara_09929122_a3d364c4f8`.
- `labels.csv`: 14 feature rows, including trouser-leg and fabric rectangles and a color point.
- Fabric appearance remains `unknown / needs_review`; its drawn region is preserved.
- `scrape_corrections.csv`: two proposed changes, fit to `regular` and leg shape to `straight`.
- `manifest.json`: baseline labels and feature-level review status for conflict detection.

The handoff passed the merge dry run without changing `data/raw/zara/scraped_products.csv` or `data/annotations/labels.csv`. Treat these as demonstration edits; applying them is a separate decision. Do not combine this example with a later review of the same photo unless you intend to resolve any conflicting labels.
