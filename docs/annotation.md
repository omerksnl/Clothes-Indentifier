# Annotation with Label Studio in Colab

The current visual annotation rules are in [the team labeling reference](etiketleme_rehberi.png).

The current labeling method, table relationships and presentation definitions are
documented in [the data and labeling guide](data_labeling.md). Label Studio keeps
its existing layout. Delivery CSVs remain recoverable source annotations; the
scoped product/photo/attribute/region tables are generated under `data/combined/`.

[Open the notebook in Google Colab](https://colab.research.google.com/github/omerksnl/Clothes-Indentifier/blob/main/notebooks/Label_Studio_Colab.ipynb).

The same browser workflow works on macOS and Windows; no local Label Studio installation or GPU is needed. The notebook clones the repository, installs Label Studio 1.23.2 in an isolated Python 3.12 server environment, mounts private Google Drive storage, creates the labeling project and imports only the shared project's tasks. Colab needs a free ngrok account/token to expose the labeling page; use a Colab Secret named `NGROK_AUTHTOKEN` or the hidden prompt. The ngrok token is passed through an in-memory `PyngrokConfig`, avoiding config-file rewrites on repeated runs. Label Studio gets a freshly generated random password on each server launch; no personal password is requested. Do not save tokens in notebook source.

### Private repository access

Opening a private notebook through Colab's GitHub integration does not authenticate `git clone` inside the runtime. The first cell reads a Colab Secret named `GITHUB_TOKEN` (enable notebook access), or asks for the token through a hidden prompt when GitHub requires authentication. The repository can remain private.

For the repository owner, prefer a fine-grained token limited to this repository with **Contents: Read-only**. Each collaborator must have repository access as well. GitHub has limitations for fine-grained tokens on repositories owned by another personal account; a collaborator whose repository is unavailable in the fine-grained selector may need their own classic token with the `repo` scope. See [GitHub's token documentation](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens). Do not share an account password or paste a token into the chat or notebook source.

Authentication is passed only through the clone subprocess environment; the remote URL stays free of credentials and no token is written to Git configuration. Clone errors are captured, redacted and explained. An existing non-Git folder is preserved rather than deleted. The first cell updates a clean existing checkout with an authenticated fast-forward pull. Local tracked edits stop the update rather than being overwritten. If a previously saved Colab copy has the old first cell, reopen the notebook from GitHub to load the update.

## One shared project

One person runs the notebook and keeps that Colab runtime active. Everyone joins the same Label Studio URL; separate Colab runtimes create separate databases and are not a shared project. The notebook imports all 266 pilot photos with no per-member partition. The owner can use Organization → Add Members to invite individual accounts to the same instance. Use the labeling queue rather than deliberately opening the same task in several browsers. One annotation is requested per task; conflicting review bundles are still rejected at merge time.

The shared owner login is `shared@clothing.local`. Each server launch generates a 24-character random password and updates the existing account hash, including after backup restoration. The notebook shows the temporary password for sharing with the team. It is kept in kernel memory, not stored as plaintext in the Drive secrets file or handoff ZIP. The database backup contains only its normal password hash. Existing browser logins for that shared account may need to sign in again after rotation; invited users' own passwords are unchanged. Rerunning cell 3 while the same server remains open shows the same current password rather than restarting everyone's session. Backups go to `CS423_labeling/<BATCH>/shared` on the host's Drive. Other people do not need Drive access merely to label through the shared server. Keep the host runtime online while people work. A new host can resume only if they have a copy of the same private backup workspace; a fresh personal Drive does not automatically contain the shared project.

The server environment is pinned to Python 3.12, independently of Colab's kernel. A free local port is selected for each launch. Startup uses an unbuffered log and periodic readiness messages. If startup stalls, the error includes redacted log output; on Linux it also captures a stack dump after 75 seconds. The timeout uses elapsed time, and local API calls bypass unrelated environment proxies.

## Review a photo

The interface displays the photo, original scraped values and editable normalized attributes. Source predictions prefill a new annotation; if opening a prediction itself, copy it to a new annotation before editing. The photo-level selections correct the labels. Source color names and material composition use editable JSON fields; their formats are shown in the notebook. Source snapshots and IDs cannot be changed through those controls.

Draw rectangles, polygons, ellipses or points for neckline, collar, sleeves, pattern, decoration, hood, fabric appearance and trouser legs. Choose a feature before drawing. Multiple regions for one feature, such as two sleeves, produce multiple long-format rows. A region can override the photo-level feature value; otherwise it inherits it. Fit and material composition require no geometry. Missing, hidden, inapplicable and known-absent values remain distinct. A missing hood or collar should not be drawn.

For colors, mark at most three regions named `color_1` to `color_3`, ordered by garment coverage. A point samples that pixel; a larger region produces its median RGB. This is a representative sampled color, not automatic color-area measurement. Avoid background, skin, highlights and shadows; rank colors manually. A polygon is preferable when a box includes substantial background. Geometry is saved as image percentages; rotated images/boxes/ellipses are rejected on export to avoid losing orientation. Use an unrotated shape or polygon instead.

Choose a review status explicitly and save with Submit. `verified` records are exported with per-feature review flags: missing regional evidence and regions labeled `unknown` become `needs_review` for that feature, while the drawn coordinates and other verified features are preserved. Such uncertain features do not overwrite source claims. The handoff summary shows the review count and example photo/feature IDs. Contradictory regions for known-absent, hidden or inapplicable values still require correction. `needs_review` permits incomplete regions; `rejected` flags an unsuitable photo. Unknown labels can be reviewed but remain masked prediction targets. Drafts, cancelled annotations and source predictions are not completed work and are not exported as reviewed labels.

## Save, resume and hand off

A background worker snapshots the local SQLite database with SQLite's backup API and copies a ZIP to private Drive every 60 seconds. Manual backup and final export create another snapshot. Abrupt runtime loss can lose work since the last successful snapshot; always run the final export before disconnecting. Resume using the same Drive folder; the new server generates a new temporary password while preserving tasks and annotations. A damaged snapshot stops restoration rather than overwriting it. If the notebook reports a backup error, fix it or export before ending the runtime.

The exported handoff ZIP contains exactly:

| File | Contents |
| --- | --- |
| `labels.csv` | `photo_id,feature,label,coords,status`; reviewed targets and regions |
| `scrape_corrections.csv` | `photo_id,column,old_value,new_value`; proposed source cell changes |
| `manifest.json` | Workspace, reviewed photo IDs/statuses and baseline labels and optional per-feature review overrides for conflict detection |

Upload the extracted files into `data/annotations/submissions/shared/<handoff>/`. The notebook does not modify canonical tables or automatically push to GitHub. Private Drive files (`runtime_secrets.json`, `server_state.zip`, `tasks.json`, raw exports and server logs) must stay out of Git. The delivery ZIP excludes them. Clear notebook outputs before saving it to GitHub.

## Apply reviews

From the repository root, run a dry run first:

```sh
python -m src.annotation.merge data/annotations/submissions/shared/<handoff>
```

Add `--apply` after reviewing the summary. Reviewed photo rows replace their previous rows in the label table, while other photos/retailers remain unchanged. Source corrections update matching `photo_id` cells in the existing brand CSV; they do not append duplicate source rows. Only `verified` source corrections are applied, and per-feature `needs_review` overrides hold back that feature even if the overall photo was submitted as verified. Visual `not_visible` and `not_applicable` values do not erase source claims. JSON whitespace alone is not a correction. The old/new cell comparison and baseline-label comparison prevent overwriting intervening edits; conflicting submissions stop the whole merge. Reapplying the same handoff is idempotent.

Before writing, originals are copied to `.cache/annotation-backups/`. Both files are validated before either changes; a write failure restores the originals. Review regenerated source seeds with care: manually reviewed labels and regions should remain protected from later scraping. Reports and collection-time audit snapshots describe the earlier unreviewed pilot and should not be mistaken for current annotation totals after a merge.

## OpenAI Batch labeling

The current human delivery contains 107 products. The remaining 159 products can
be labeled with image input and retailer metadata using the Batch Responses API.
The human work uses boxes for sleeves, legs and texture samples, and mostly points
for colors. Fit and composition use source metadata. The prompt distinguishes
cotton composition from smooth appearance and visible fleece from hidden lining.
The human set covers trousers, sweatpants, T-shirts and sweatshirts. It provides
no reviewed shirt or sweater examples, and its uncertain rows are not ground truth.

Store the API key in the ignored project-root `.env` as `OPENAI_API_KEY=...`.
Run these commands from the repository root:

```sh
python -m src.annotation.openai_batch prepare
python -m src.annotation.openai_batch submit
python -m src.annotation.openai_batch collect
```

Preparation writes local images as data URLs into an ignored JSONL file. Each
product has a unique custom ID and the human-reviewed products are excluded.
Submission records the remote batch ID locally and blocks repeated submission
from the same run folder. Collect again while the batch is pending. If creation
times out, inspect the account's batches using the recorded input file ID before
starting another submission. Failed and missing requests are listed in the report.

Collection writes a normal review bundle under
`data/annotations/submissions/openai/openai-labeling-v2/`, including AI provenance.
All model labels have `needs_review` status. The existing merge command can apply
the label rows, while source corrections await human verification. Color RGBs are
sampled from the original image pixels at the model-selected coordinates.

The default model is `gpt-5.4-mini-2026-03-17`. Batch token rates are configured
as USD 0.375 input, 0.0375 cached input and 2.25 output per million tokens,
checked on 2026-11-26. The preparation estimate assumes 5,000 input and 1,500
output tokens per product. The final `.cache/openai-labeling-v2/cost.json` reports
returned usage, calculated cost, failed/missing products and cost per successful
product. It is a usage-based calculation, not an account billing statement.
Model quality and coordinate accuracy require inspection of the returned labels.

- [Model and pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
- [Batch API](https://developers.openai.com/api/docs/guides/batch)

## Verification and references

Tests cover complete shared-project coverage, all geometry types, RGB sampling, required evidence, draft handling, source/label conflict detection, dry runs and idempotent updates. Label Studio's actual configuration parser and a local browser/server integration are checked separately. Google Drive authorization and the ngrok tunnel require the annotator's own Colab session; they cannot be exercised with this repository's test data alone.

- [Label Studio start settings and ngrok setup](https://labelstud.io/guide/start.html)
- [Prediction import and copying](https://labelstud.io/guide/predictions)
- [Choices and regional controls](https://labelstud.io/tags/choices)
- [Editable text controls](https://labelstud.io/tags/textarea.html)

## Completed labeling run on 2026-11-26

The 107 human-labeled products remain in
`data/annotations/submissions/shared/team_20261105/labels.csv`.
The other 159 products have 2,958 AI label rows in
`data/annotations/submissions/openai/openai-labeling-v2/labels.csv`.
The product sets have no overlap. AI labels are marked `needs_review`.
An independent human-reviewed evaluation is needed to measure label accuracy.

The first batch cost USD 0.24742275 and produced inconsistent coordinate units.
A second batch used named, bounded percentage fields and cost USD 0.254916375.
Total usage-based cost was USD 0.502339125, or USD 0.0031593656 per final product
including the discarded first run. The report in
`reports/openai_labeling_cost.json` records both batch IDs and token counts.
One response combined a concrete decoration with unknown. The concrete label
was retained and the uncertainty was preserved in the annotation note.
