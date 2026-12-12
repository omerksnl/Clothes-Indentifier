# Target selection diagnostic — 2026-12-12

The B attribute model can recover many attributes once it receives the intended garment. This change adds target selection to the demo; it does not train new weights or change the automatic V2 benchmark protocol.

The demo offers automatic selection, a requested garment type, or a manual box defined by two clicks on opposite corners in the selection preview. Include the whole target garment where visible. A third click starts a new box. Changing the photo or selection mode clears the old box and results. The selected type controls detector queries and target-family checks; B still predicts its own garment class. Multiple or unverified candidates fall back to the full photo. Use a manual box when that happens. Manual boxes bypass the router and detector, use the exact selected extent without extra padding, and receive the same 384px model preprocessing.

## Paired diagnostic, not a benchmark upgrade

`cohort.json` was fixed before assisted inference: nine previously identified wrong-target examples and one lexicographically selected all-discrete-correct control per garment type. It is a small, deliberately biased cohort. The provided garment type comes from the frozen reference labels, so the type-guided arm has additional information. Do not quote these scores as automatic validation performance or compare them with a model receiving only the image.

| Metric, same 15 photos | Frozen automatic input | Reference-type-guided input |
|---|---:|---:|
| Selection macro F1 | 0.4445 | 0.7899 |
| Garment type accuracy | 46.67% | 100.00% |
| RGB MAE (0–255) | 81.71 | 46.05 |

All six controls retained zero known discrete-field errors. Eight of the nine failure examples reduced their discrete errors; one had unchanged discrete errors. 6 guided cases used full-image fallback. Correct type predictions do not prove good localization; inspect the original/crop triplets in [comparison.html](comparison.html). Errors remain in fabric appearance, decoration and shape fields, and some RGB estimates remain poor. Providing a type does not solve occlusion or ambiguous boxes.

B checkpoint SHA-256: `a60fff414b0c00ecb5c9b060430df2caccc56a05b6194fe650891913db235fc0` (seed423, best epoch15). Source 8K router and model parameters are unchanged. Automatic baseline predictions and frozen inputs come from `../B_validation_demo_20261212/`. Assisted predictions, chosen boxes, before/after wrong-field lists, per-feature F1, RGB errors and times are stored alongside this report. All decisions use threshold0.5. CPU float32, four Torch threads, offline cached Grounding DINO. Median guided request time: 4.99s. One recorded request took 319.06s during a host/tool interruption; timings are retained, and this is not a controlled speed benchmark.

Three additional hand-drawn diagnostic ROIs are recorded in `manual_predictions.json`, with their coordinates, model predictions and remaining errors. These are human-assisted examples, not additions to the automatic evaluation. Browser checks used the real B model: both manual and type-guided selection recovered the white shirt where the coarse router predicted trousers. Incomplete selection gives a clear error instead of reusing an old box. Screenshots: `manual_demo.jpg` and `type_guided_demo.jpg`.

## Color reference review

The 17 highest-RGB-error validation photos were visually reviewed with their reference points marked, using the three `color_review_*.jpg` sheets. This is a targeted audit, not an audit of all300 photos. Sixteen photos have points on the intended garment. Five of those also need a separate rank/distinct-color review because two or more points sample near-duplicate shades, sometimes omitting another clear garment color. These cases are listed in `color_reference_review.csv`; no replacements were invented.

For `lcw_w6ec77z8_2c6c77dd0a`, rank1 samples bare forearm at (52%,55%) instead of the burgundy sweatshirt. `color_correction_proposal.json` records a proposed clean fabric point and the exact sampled RGB; red/green markers are shown in `color_correction_proposal.jpg`. It is a proposal only. Frozen and current annotation files were not edited. Several large RGB errors instead coincide with a wrong automatic crop, e.g. the light-blue shirt `mango_37061356_401bc8808e`; its on-shirt reference point was preserved.

No training, held-out test or paid API requests were run. Training code, cached V2 boxes and dataset snapshots were not modified. The original 300-photo image-only B validation score remains **0.6818522095**.
