# Balanced 600-product AI annotation round: review handoff

This is an immutable results handoff for reviewers. The purpose is to identify
and correct actual labeling/data problems and collect actionable feedback for
the next iteration. Reaching 600 usable products is not a requirement: unsuitable
products, mismatched source records and unusable photos may be excluded with a
reason. Do not fill gaps with invented labels or replacement examples.

## Recorded outcome

| Item | Value |
| --- | ---: |
| Submitted products | 600: 100 per original garment class |
| Responses received | 600 |
| API failures | 0 |
| Responses accepted by the local converter | 449 |
| Responses rejected by local checks | 151 |
| Usage-derived cost, USD | 3.83960895 |

Passing conversion is not proof of visual correctness. Failing conversion is not
proof that every label in that response is wrong. Reviewers should distinguish
model mistakes, source/photo problems, validator constraints and uncertainty.

## Files

- `task_snapshot.json`: all 600 tasks, source snapshots, product IDs, photo IDs
  and image paths for this exact run. The images already exist under
  `data/raw/images/mango/` and `data/raw/images/lcw/` in the repository.
- `model_predictions.json`: parsed model predictions for all 600 products,
  including the 151 responses that failed local checks.
- `raw_responses.jsonl`: complete API responses, with per-request identifiers,
  token usage and original response bodies; includes all 600 responses.
- `ai_labels.csv`: converted labels/regions for 449 products, including explicit
  AI/model/Batch provenance. They are `needs_review`, not human ground truth.
- `labels.csv`, `scrape_corrections.csv`, `manifest.json`: the corresponding
  existing-format handoff; these have not changed active training/source tables.
- `label_studio_predictions.json`: converted predictions for review in the
  existing Label Studio interface, not human annotations.
- `failures.csv`: the 151 local-check failures and their recorded reasons.
- `review_queue.csv`: additional checks flagged among the converted results.
- `instructions.txt`, `schema.json`, `plan.json`: exact instructions, output
  contract, saved rates, model and hashes used for this run.
- `cost.json`: usage totals, coverage, failures and calculated cost.
- `feedback.json`: initial project-owner feedback: token cost is too high for
  scaling. At this round's unit cost, 9,800 products would cost about USD 62.71,
  excluding retries. No cost optimization or model/provider change was applied
  in this handoff.
- `files_manifest.json`: file sizes and SHA-256 hashes.

## Review rules

Use `docs/etiketleme_rehberi.png` and `docs/data_labeling.md` as the annotation
reference. Check the actual selected photo against the intended retailer product;
do not propagate visibility or coordinates across alternative photos. Keep
composition/fit metadata distinct from visible texture. Preserve AI/human
provenance, and distinguish `unknown`, `not_visible`, `not_applicable` and actual
absence. Exclude bad source data instead of forcing every row to become usable.

Work in a separate review folder, for example
`data/annotations/reviews/balanced600_v1/<reviewer>/`; preserve all files in this
handoff unchanged. Record actual corrections in `review_changes.csv`, with
`photo_id,product_id,feature,old_value,new_value,action,reason,evidence,reviewer`.
For `action`, use `corrected`, `excluded`, `unchanged` or `uncertain`. Evidence
should identify the visible detail or the source/validator mismatch. Store
corrected annotation/data copies alongside the change log; preserve their schema.

Write `review_findings.md` with recurrent failure patterns and concrete example
photo IDs. Separate `label_error`, `region_error`, `source_data_error`,
`unusable_image`, `validator_error` and `needs_human_decision`. In a separate
`pipeline_feedback.md`, recommend specific improvements to the prompt, schema,
source selection, validation or token cost. Model/provider alternatives may be
proposed, but not run as paid experiments during this review.

Do not modify the model/notebook/pipeline in this review, overwrite original
outputs, automatically merge new-brand results using the Zara-only command, or
start training/API jobs. Pipeline changes will follow the combined review.
