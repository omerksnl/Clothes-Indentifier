# Team annotation submissions

The host runs the [Colab notebook](https://colab.research.google.com/github/omerksnl/Clothes-Indentifier/blob/main/notebooks/Label_Studio_Colab.ipynb) once; the team joins the same Label Studio URL and labels the shared project.

Unzip a completed handoff and upload its three files into a new dated folder:

```text
submissions/
  shared/20261027T180000Z/
    labels.csv
    scrape_corrections.csv
    manifest.json
```

Use the shared folder. Keep older handoffs so the reviewer can identify revisions. Do not upload server backups, credentials, raw Label Studio exports, logs, or the entire Drive folder. The notebook's delivery ZIP contains only the three handoff files.

The project owner applies a selected set of handoffs, usually the latest shared export:

```sh
python -m src.annotation.merge data/annotations/submissions/shared/20261027T180000Z
python -m src.annotation.merge data/annotations/submissions/shared/20261027T180000Z --apply
```

Without `--apply`, this only validates and reports proposed changes. With it, source cells are updated in `data/raw/zara/scraped_products.csv` and the reviewed photos' feature rows replace their existing rows in `data/annotations/labels.csv`. Source corrections from `needs_review` or `rejected` products are held back. Changes made since the annotator's snapshot cause a conflict; nothing is written until it is resolved. A local backup is created before applying changes.

See [the annotation guide](../../../docs/annotation.md) for details.

## Example handoff

[The first one-product export](shared/example_20261027T182751Z/) includes the actual three-file output and a short explanation. It is a workflow example and has not been applied to the main data tables.
