# OpenAI annotation of the balanced 600-product round

Use `notebooks/OpenAI_Labeling_Colab.ipynb` for automated annotation. This reuses
`src.annotation.openai_batch`; the human Label Studio notebook and layout remain
unchanged. A CPU Colab runtime is sufficient.

## Data and rules

The input is the fixed `output/balanced_600_v1/tasks.json` selection: 100 products
in each of six classes, with one selected photo per product. Selection identities,
image hashes and the task manifest are checked before requests are prepared.
Human annotations and other gallery photos are not sent to the model.

The v2 prompt is a compact English implementation of `docs/data_labeling.md`
and the reference-box/target-garment rules from `docs/etiketleme_rehberi.png`.
Both guide hashes, the exact prompt, JSON schema,
task snapshot, model snapshot and request hash are saved with each run.

Sleeves use the team's long reference rectangles; trouser regions show the lower
leg and hem. Waist closure is separate from front pleats and supports simultaneous
button/zip and drawstring labels. Fabric composition and fit come from source
metadata. Color RGB values are sampled locally from the supplied photo at the
model's ranked points. Visibility and geometry are never copied to another photo.

All AI rows remain `needs_review`. Geometry checks verify coordinate validity and
label consistency, not whether a box is visually correct. Review the notebook's
overlays and `review_queue.csv` before using these labels for training. AI labels
are not independent human validation/test references.

## Model and cost

Default model: `gpt-5.4-mini-2026-03-17`, high-detail image input, reasoning `none`,
Responses API with structured outputs and Batch processing. This is a practical
volume/cost choice, not a measured claim of annotation accuracy on this dataset.

Batch rates recorded on 4 December 2026, USD per million tokens:

| Input | Cached input | Output |
| ---: | ---: | ---: |
| 0.375 | 0.0375 | 2.25 |

The v2 estimate assumes 3,500 input and 1,000 output tokens per product:
approximately **USD 2.14 for 600 products**, before exclusions. This is not a measured
quality/cost result, a spending cap or an
invoice. Actual cost is calculated from returned input/cached/output token usage
and the saved rates, including billed reasoning and unusable responses. Reports
identify completed responses with missing usage instead of silently treating them
as free. If changing models, explicitly supply that model's verified Batch rates.

Sources: [model and supported interfaces](https://developers.openai.com/api/docs/models/gpt-5.4-mini),
[Batch workflow and limits](https://developers.openai.com/api/docs/guides/batch),
[Batch pricing](https://developers.openai.com/api/docs/pricing?pricing=batch).

## Colab workflow

1. Add `GITHUB_TOKEN` (read access to the private repo) and `OPENAI_API_KEY` to
   Colab Secrets, with notebook access enabled.
2. Run the setup and Drive cells. Keep the same `RUN_NAME` when resuming.
3. Run preparation to validate 600 images and inspect the estimate. This makes no
   API calls. Prepared request JSONL stays below the 200 MB Batch limit.
4. Run the submission cell to send the paid Batch. Its identifier is saved on
   Drive. Re-running returns that identifier rather than sending a duplicate.
5. Run the status/results cell as needed. OpenAI processing continues if Colab
   closes; reopen with the same run name to collect the results.
6. Review the sample overlays and download the delivery ZIP.

If Batch creation times out after file upload, inspect the API dashboard using
the saved input-file identifier before retrying. The code refuses a blind second
submission. Failed/expired/cancelled batches may contain usable partial results;
successful responses are exported and missing/error rows are listed separately.
There is no automatic paid retry. Repeated collection overwrites the same
per-batch report and does not accumulate duplicate charges in the report.

## Outputs

Run state and raw request/response files stay under the owner's private Drive:
`MyDrive/CS423_labeling/openai/<RUN_NAME>/`.

The `delivery/` folder contains:

- `ai_labels.csv`: labels and regions with AI/model/Batch provenance.
- `labels.csv`, `scrape_corrections.csv`, `manifest.json`: the existing handoff
  format. These do not update source tables automatically.
- `label_studio_predictions.json`: importable review predictions, not human
  annotations; uses the existing Label Studio interface and local image paths.
- `model_predictions.json`: original parsed model outputs, including outputs that
  later fail annotation validation.
- `failures.csv`, `review_queue.csv`: failed/missing responses and review issues.
- `cost.json`: saved rate table, usage totals, derived cost and class coverage.

Keep this AI delivery separate from the human annotation delivery. The old
Zara-only merge command is not a multi-brand ingestion pipeline and must not be
applied directly to this Mango/LCW round. Tokens are loaded into process memory;
the delivery ZIP excludes credentials and base64 request files.

## Local preparation

For the local background worker, put the API key in the ignored
`.env.labeling600` file as `OPENAI_API_KEY=...`. Then run
`python -m src.annotation.run_labeling`. The worker saves its Batch identifier,
status, cost report and delivery under `.cache/balanced600_openai_background_v2/`.
It polls every 30 seconds and can resume the same Batch after restarting. Do not
run two workers for the same run; a lock prevents concurrent submission. If a
process is forcibly terminated, check that its PID is no longer running before
removing a stale `worker.lock`. `--prepare-only` validates and prepares all 600
requests without reading a key or contacting OpenAI.

The Colab setup cell also detects an old helper module and explains that local
changes must be pushed before a notebook can clone them. Re-run setup after
pushing. Downloading only the notebook does not update the helper Python files.

From the repository root:

```powershell
python -m src.annotation.openai_batch prepare --tasks output/balanced_600_v1/tasks.json --run .cache/balanced600_openai
python -m src.annotation.openai_batch submit --run .cache/balanced600_openai
python -m src.annotation.openai_batch collect --run .cache/balanced600_openai
```

Only the first command is offline. The next command submits paid requests. The
local helper uses `OPENAI_API_KEY` from the environment or the ignored `.env`.

## Review-driven v2

The review in `data/annotations/reviews/balanced600_v1/ai_review/` remains separate
from original results and from human ground truth. The follow-up
[audit](reviews/balanced600_v1_audit.md) found that 16 of its 17 exclusions still
show useful attributes. The notebook and worker use the audited exclusion list
in `review_audit/excluded_photos.csv`: only the folded stack is excluded, leaving
599 requests. Close-ups retain visible features; cropped features are not_visible.
This is request coverage, not a claim of 599 correct or training-ready examples.

Use [the review prompt](annotation_review_prompt.md) for subsequent rounds.
Compare actual CSV changes with the change log and inspect photo evidence before
adopting review findings in the pipeline or active labels. An AI review remains
AI provenance and needs_review. Partial visual checks are not full verification.

`labeling_v2.py` provides a shorter English prompt and feature-specific region
arrays. Single-label regions inherit their global value; decoration/closure use
their own vocabularies. Fit/composition are copied locally from source metadata.
Invalid attributes or regions are masked per feature and logged with
`validator_flag`, preserving valid unrelated fields and the original raw response.
Front-only hood absence remains conservative. White-looking color points are only
warnings when source colors provide no light-color evidence; white garments are
not automatically rejected.

New runs use schema version 2 and reasoning `none`, with a 3,500 output-token cap.
Cost reports separately record returned reasoning-token totals. Existing v1 runs
retain their strict historical conversion and saved prices. Use a fresh run name
for v2; old snapshots and reviewed label copies are not rewritten or reprocessed.
No paid comparison or measured quality improvement is implied by these changes.

The next local run is `balanced600_openai_background_v2_corrected_20261205_r1`.
It uses the repaired 600-selection snapshot with one recorded exclusion (599
requests). Visible concrete regional attributes explicitly require boxes, and
bottom-garment color samples must avoid the central crotch/background gap.
Corrected labels stay separate from the new model responses for comparison.
