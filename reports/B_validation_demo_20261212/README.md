# Real B validation replay and demo examples

The uploaded seed 423 B checkpoint is verified: SHA256 `a60fff414b0c00ecb5c9b060430df2caccc56a05b6194fe650891913db235fc0`, best epoch 15. Replaying its 300 validation photos reproduces macro-F1 **0.681852209526513** exactly; garment-type accuracy is **79.33%**. This is development validation, not a new untouched test.

## Open the results

- [Interactive gallery](gallery.html):34 curated successful/error cases, type/attribute filters, full reference/prediction tables, color swatches, original photo, frozen crop and 384 pixel network input.
- [All300 case rows](all_validation_cases.csv), [predictions](validation_predictions.json), [metrics](validation_metrics.json).
- [Replay provenance](replay_verification.json), [original checkpoint validation metrics](checkpoint_validation_metrics.json).
- [Real UI check](live_demo_check.json): actual B outputs, result clearing and gallery filter observations.
- [Success screenshot](demo_real_B_success.jpg), [target-mismatch screenshot](demo_real_B_target_error.jpg), [filtered gallery screenshot](gallery_verified.jpg).

The gallery works as a local HTML file with its adjacent `images/` folder. A local session also serves it at `http://127.0.0.1:7863/gallery.html`; the real demo is at `http://127.0.0.1:7862`. These loopback services are session-dependent, not public deployments. Download the directory or clone the repo to retain the gallery. GitHub's file viewer does not execute the HTML.

## What the visual checks show

**Target selection can cause several errors together.** For `mango_37051437_489ee82c66`, the recorded target is the gray T-shirt but the frozen box selects trousers. Live inference also selects trousers. For `lcw_w5ga79z8_3bc66fbea3`, a shirt reference is paired with a jeans crop. For `lcw_w6ea97z8_54b396e176`, a sweatpants reference is paired with a sweatshirt crop. These are observed examples, not an estimated routing-error rate. The image-only router has no explicit user-specified target when several garments are present.

**Attribute errors also remain when the intended garment is visible.** `lcw_s5ki05z8_3c405f5296` retains the whole trousers but predicts `denim` against the recorded `smooth` surface. `lcw_s6e257z8_0a9cdd6611` predicts `wide` against `straight`; `lcw_s6lm96z8_19fbfdad34` predicts `solid` against `striped`. These are reference mismatches. Their presence does not prove cropping is their cause, nor does it independently validate every reference label.

**A large RGB error can include a reference problem.** In `lcw_w6ec77z8_2c6c77dd0a`, the stored primary color point `(52%,55%)` lies on the exposed forearm rather than the burgundy sweatshirt. The stored RGB is `[220,189,171]`; B predicts about `[24,11,13]`. The same point exists in both frozen and current labels. See [point evidence](reference_point_issue.jpg) and [review flag](reference_review_flags.csv). This was flagged, not corrected; the frozen benchmark and reported scores remain unchanged. Conversely, `mango_37061356_401bc8808e` has a light shirt reference but a dark trousers crop, showing a different source of a large RGB error.

These observations support a later target-selection experiment and a scoped reference-color review. They do not establish that all failures come from routing, or that simply adding more photos will fix them.

## Input and runtime checks

The frozen V2 parent cache hash, source-router checkpoint hash and full input-manifest hash match B's `run.json`. Every validation source image, encoded reference target and rendered crop pixel hash matches its saved input manifest. Labels from the current working set of 10,774 photos were not substituted for B's frozen references. The original 300 validation IDs and default thresholds0.5 were retained; no detector preparation, training, held-out test, label edits or paid API calls were performed.

The replay uses CPU float32 with 4 threads and the package versions recorded in `replay_verification.json`. This differs from B's training environment; equal aggregate F1 does not establish identical raw per-photo floating-point outputs to the original unavailable prediction file. The new prediction file is explicitly a local replay, not the original Colab export.

The real UI checks load the matching8K router, Grounding DINO and B. Two observed CPU latencies were 13.743s and4.643s, including different cache/loading conditions. They are not a speed benchmark. The colleague's independent Colab T4 checks remain in [the existing live verification record](../../app/B_live_verification_20261212.md); this pass did not repeat training or overwrite that record.

## Presentation examples

Use the individual panels directly; no slides or report draft were rewritten:

| Purpose | Photo / panel | Point to explain |
| --- | --- | --- |
| Successful prediction | [Navy T-shirt](images/mango_87099217_6d80a9285d.jpg) | Known discrete fields match; color error is small. |
| Successful second category | [White shirt](images/lcw_w5kt89z8_143331a93a.jpg) | Same multi-head pipeline on a different garment. |
| Wrong target | [T-shirt versus trousers](images/mango_37051437_489ee82c66.jpg) | A plausible crop can select a different garment from the reference product. |
| Surface-texture mismatch | [Cream trousers](images/lcw_s5ki05z8_3c405f5296.jpg) | Correct garment visibility does not guarantee correct fine attributes. |
| Fine-pattern mismatch | [Striped trousers](images/lcw_s6lm96z8_19fbfdad34.jpg) | Thin stripes can disappear in a 384 pixel representation; this is a hypothesis, not a causal result. |
| Reference-color issue | [Recorded point on skin](reference_point_issue.jpg) | Visually inspect reference points before blaming every RGB error on the model. |
