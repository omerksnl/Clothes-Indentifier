# Team annotation submissions

Each member uses the same [Colab notebook](https://colab.research.google.com/github/omerksnl/Clothes-Indentifier/blob/main/notebooks/Label_Studio_Colab.ipynb) with a different `MEMBER`: `member1`, `member2`, or `member3`.

Unzip a completed handoff and upload its three files into a new dated folder:

```text
submissions/
  member1/20261027T180000Z/
    labels.csv
    scrape_corrections.csv
    manifest.json
```

Use your own member folder. Keep older handoffs so the reviewer can identify revisions. Do not upload server backups, credentials, raw Label Studio exports, logs, or the entire Drive folder. The notebook's delivery ZIP contains only the three handoff files.

The project owner applies a selected set of handoffs, usually the latest from each member:

```sh
python -m src.annotation.merge data/annotations/submissions/member1/20261027T180000Z
python -m src.annotation.merge data/annotations/submissions/member1/20261027T180000Z --apply
```

Without `--apply`, this only validates and reports proposed changes. With it, source cells are updated in `data/raw/zara/scraped_products.csv` and the reviewed photos' feature rows replace their existing rows in `data/annotations/labels.csv`. Source corrections from `needs_review` or `rejected` products are held back. Changes made since the annotator's snapshot cause a conflict; nothing is written until it is resolved. A local backup is created before applying changes.

See [the annotation guide](../../../docs/annotation.md) for details.
