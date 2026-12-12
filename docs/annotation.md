# Label Studio annotation

The [Colab notebook](../notebooks/Label_Studio_Colab.ipynb) hosts the original Zara pilot's shared Label Studio project. The current multi-retailer dataset uses reviewed CSV deliveries described in the [data guide](data_labeling.md) and [review procedure](annotation_review_prompt.md); do not apply the pilot merge command to those owner deliveries.

## Shared pilot workspace

One host runs the notebook; annotators join the same URL. Separate Colab runtimes create separate databases. The notebook uses an isolated Python 3.12 / Label Studio 1.23.2 server and a private Drive workspace. For a private repository, enable the `GITHUB_TOKEN` Colab Secret; for the tunnel, use `NGROK_AUTHTOKEN`. Keep credentials out of notebook source and Git.

Each launch creates a temporary password for `shared@clothing.local`. Private Drive backups preserve the database, not the plaintext password. Rerunning the active server cell reuses the running instance. Automatic backups run every 60 seconds; run final export before disconnecting. A replacement host needs the same backup workspace to resume.

## Labels and regions

Review source suggestions against the actual image. Draw rectangles, polygons, ellipses, or points for visible feature evidence. Geometry uses original-image percentages; rotated regions are rejected. Missing, hidden, inapplicable, and known-absent values stay distinct. Fit and material composition require no geometry.

For up to three representative colors, rank regions by garment coverage. A point samples one pixel; a larger region supplies its median RGB. Avoid skin/background/highlights. This is manual representative sampling, not automatic color-area measurement.

Submit an explicit review status. Drafts and source predictions are not completed annotations. Unknown/missing regional evidence remains masked or needs review and does not silently replace a known source claim.

## Export and merge

Export contains `labels.csv`, `scrape_corrections.csv`, and a conflict-detection `manifest.json`. Keep the database, task/prediction JSON, server logs, and runtime secrets private. Upload reviewed pilot deliveries under `data/annotations/submissions/shared/<handoff>/`.

```sh
python -m src.annotation.merge data/annotations/submissions/shared/<handoff>
```

Review the dry-run summary before adding `--apply`. Baseline-label/source-cell comparisons prevent overwriting intervening changes; conflicts stop the merge. Only verified source corrections apply. Backups are written to `.cache/annotation-backups/` before mutation. Merged pilot tables are generated under `data/combined/`.

## Historical pilot provenance

The original pilot contains 107 human-labeled products and 159 non-overlapping AI-labeled products. AI deliveries remain in `data/annotations/submissions/openai/`; they are not independent human verification. The discarded and corrected API batches together cost USD 0.502339125; [usage records](../reports/openai_labeling_cost.json) retain batch IDs and token counts. Pilot counts do not describe the current 10,800-photo selection.
