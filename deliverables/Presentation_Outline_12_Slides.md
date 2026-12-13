# Multi-Attribute Clothing Recognition: 12-slide outline

English working presentation, updated 13 December 2026. No course identifier appears in the slides. Target duration: 11 minutes 20 seconds.

Final color/leg experiment results and actual screenshots of the revised demo remain pending. The current overall reference is Final B.

## Slide 1. Multi-attribute clothing recognition

Target time: 30 seconds

One target garment, visible attributes and color

Presenter notes:

- Introduce the task and team.

## Slide 2. Recognize the garment and its visible details

Target time: 45 seconds

Six categories share an attribute vocabulary with explicit applicability

Presenter notes:

- Use a shirt and trousers to explain why collar and leg shape apply to different items.
- Unknown and not applicable have different meanings. Fiber percentages and subjective fit are outside the learned visual task.

## Slide 3. The current training pool contains 10,169 images

Target time: 60 seconds

Fixed validation and test sets contain 300 photographs each

| Source | Training photographs |
| --- | --- |
| LC Waikiki | 6,060 |
| Mango | 1,441 |
| Koton | 1,250 |
| DeFacto | 941 |
| Loft | 477 |

Presenter notes:

- There are 10,800 selections, 10,769 accepted and 31 excluded.
- 76.53% of training photographs show people wearing garments. Flat-lay and product-only are separate labels.
- Validation includes only LC Waikiki and Mango. No retailer-heldout generalization result is established.

## Slide 4. Fine-tuning improves the common local baseline

Target time: 65 seconds

All four approaches use the same historical 100-photo subset

| Approach | Macro-F1 | Type accuracy | RGB MAE |
| --- | --- | --- | --- |
| Classical descriptors | 0.4926 | 52% | 44.83 |
| Frozen ResNet-50 | 0.5840 | 71% | 30.16 |
| Fine-tuned ResNet-50 | 0.6275 | 77% | 31.28 |
| GPT v2 cache | 0.6317 | 61% | 48.45 |

Presenter notes:

- The cached GPT rerun follows inspection of earlier prompt failures. Treat this as diagnostic evidence.
- The small GPT versus fine-tuning F1 gap does not establish an overall winner. Accuracy and RGB error tell different stories.

## Slide 5. Training adapts the encoder in stages

Target time: 60 seconds

Masked objectives account for valid targets across the effective batch

| Training component | Configuration |
| --- | --- |
| Initialization | ImageNet ResNet-50 |
| Unfreezing | Heads, then layer4, then full encoder |
| Encoder / head learning rate | 3e-5 / 1e-3 |
| Optimizer / weight decay | AdamW / 1e-4 |
| Effective batch / epoch cap | 32 / 25 |
| Early stopping / threshold | Patience 5 / multilabel 0.5 |

Presenter notes:

- Explain the micro-batch denominator problem with one visible label versus many labels.
- Batch-normalization statistics stay fixed. Horizontal flips preserve colors; strong color jitter is excluded.

## Slide 6. A correct label can accompany the wrong crop

Target time: 60 seconds

Localization and attribute prediction have different failure modes

Presenter notes:

- The left photograph targets the sweatshirt, but its saved crop contains trousers.
- Do not move a valid color point into a crop of another garment.
- This is one inspected example, not an estimate of detector accuracy.

## Slide 7. More data did not improve every recorded model

Target time: 50 seconds

Historical 300-photo test scores retain their original snapshots

| Training images | Classical F1 | Frozen F1 | Fine-tuned F1 |
| --- | --- | --- | --- |
| 2,995 | 0.4608 | 0.5460 | 0.6123 |
| 4,789 | 0.4300 | 0.5502 | 0.6396 |
| 8,383 | 0.4210 | 0.5628 | 0.6311 |

Presenter notes:

- These results include reference and environment changes, so they are not a clean data-size ablation.
- Do not present inspected historical tests as a new untouched final evaluation.

## Slide 8. Earlier B is stable across three training seeds

Target time: 65 seconds

Learning-rate and input-policy controls use the fixed validation images

| Run / input | Encoder LR | Validation F1 |
| --- | --- | --- |
| A / V2 crops | 1e-5 | 0.669418 |
| B / V2 crops | 3e-5 | 0.681852 |
| C / upper crops | 3e-5 | 0.679671 |
| D / full image | 3e-5 | 0.668343 |

Presenter notes:

- A uses RTX 4050; B/C/D use L4. A versus B does not isolate a pure LR effect.
- The seed mean and standard deviation apply to B on 8,383 training images, not Final B.
- Default thresholds slightly outperform the recorded cross-fitted aggregate.

## Slide 9. Final B remains the overall validation reference

Target time: 70 seconds

Macro-F1 and garment-type accuracy measure different outcomes

| Variant | Macro-F1 | Type accuracy | RGB MAE |
| --- | --- | --- | --- |
| Final B | 0.686401 | 78.00% | 32.77 |
| ConvNeXt V2 Tiny | 0.672538 | 77.00% | 34.49 |
| Spatial attention | 0.675085 | 76.33% | 30.21 |
| GradNorm | 0.669136 | 78.33% | 32.98 |
| Rarity sampling | 0.682109 | 78.67% | 35.29 |

Presenter notes:

- Final B has 0.6864 macro-F1 and 78% type accuracy. Do not describe the F1 as accuracy.
- Attention lowers RGB error while total F1 falls. These are feature tradeoffs.
- Sampling changes hardware, precision and micro-batch as well as the data draws.

## Slide 10. Concrete garment details still need attention

Target time: 65 seconds

Sampling improves length and collar F1, but barely changes leg shape

| Feature | Final B F1 | Sampling F1 |
| --- | --- | --- |
| Leg shape | 0.5519 | 0.5536 |
| Trouser length | 0.6481 | 0.7199 |
| Collar shape | 0.6539 | 0.7052 |
| Fabric appearance | 0.4229 | 0.3095 |

Presenter notes:

- Tapered recall improves but straight-leg recall falls. Aggregate leg improvement is small.
- Denim false positives increase from 2 to 12; texture ambiguity is not the whole explanation.
- The new label/crop corrections are prepared data changes, not measured model improvements.

## Slide 11. The demo confirms the garment before analysis

Target time: 65 seconds

User-assisted selection stays separate from automatic evaluation

Presenter notes:

- Upload begins detection. Confirm the first crop, reject to the second, or select a box manually.
- The result places the crop on the left and colors plus known applicable features on the right.
- Color dots indicate hue/saturation space, not locations on the garment. The revised UI awaits user review.

## Slide 12. Contributions and final delivery

Target time: 45 seconds

Complete the color and leg experiments, then freeze model selection

| Team member | Recorded contribution |
| --- | --- |
| Ömer Kaan Şanal | Training, loss/RNG corrections, local A, integration |
| Metin Bora Baysal | Error analysis, visualization, demo foundation, review |
| Emir Öztop | Colab B/C/D, thresholds, seed repeats, handoffs |

Presenter notes:

- Explain individual contributions rather than treating Git authorship as hours worked.
- Keep the final two experiments separate from already completed results.
- AI tools supported coding, labeling/review and drafting. The team remains responsible for the final submission.
