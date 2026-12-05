# balanced600_v2 results handoff

Batch: `batch_6b13dd4b5bb08190834ad739b3a73778`.
Model: `gpt-5.4-mini-2026-03-17`, reasoning `none`, schema version 2.
Input/code revision: `974f113ecf8397ba4df35b15568c67559dfbfff4`.

599 of 599 API responses completed; zero API failures or missing responses.
All 599 responses converted with field-level normalization. This is coverage,
not proof of visual accuracy: invalid/uncertain fields may have been masked or
regions removed. Every annotation remains AI-origin `needs_review`.

Usage-derived cost: USD 0.715660125 (includes all received responses).
Input tokens: 1,163,869; output tokens: 165,181; reasoning tokens: 0.
This is calculated from returned usage and the saved rates, not an invoice.

`raw_responses.jsonl` and `model_predictions.json` preserve all raw responses and
parsed model predictions. `labels.csv`, `ai_labels.csv`, and
`label_studio_predictions.json` contain the normalized review exports.
`review_queue.csv` records masking/region/quality flags. `manifest.json` contains
conversion notes; `cost.json` contains usage, flags and saved rates.
The exact selected tasks, instructions, schema, exclusion and plan are included.
`files_manifest.json` records byte hashes for this immutable handoff.

## Review flags

- `validator_flag:region_without_known_value`: 948
- `validator_flag:front_only_hood_absence`: 169
- `type_differs_from_source_selection`: 10
- `validator_flag:hood_applies_to_tops`: 38
- `suspicious_background_color_point`: 5
- `known_attribute_without_region`: 11
- `validator_flag:inapplicable_attribute`: 18
- `validator_flag:invalid_region_attribute_masked`: 27
- `validator_flag:invalid_attribute`: 56

Flag counts can overlap within a photo. Inspect raw predictions as well as the
normalized exports; a successful conversion may include unknown values.
Compare against `data/annotations/current/balanced600_v1/` and use
`docs/annotation_review_prompt.md` with this v2 handoff as the new review input.
Keep photo evidence, actual CSV changes, and unresolved suggestions distinct.
Do not overwrite the corrected v1 baseline or promote this run to human ground
truth. No training or additional paid labeling was started while collecting it.
