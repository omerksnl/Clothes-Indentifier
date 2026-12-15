# Experiment reasoning and lessons

## Hypothesis, observation and decision

| Question | Recorded observation | Supported interpretation |
|---|---|---|
| Does increasing data automatically fix every attribute? | Earlier B to Final B: macro-F1 0.681852 → 0.686401; neckline improves, some other features regress | More data and label revisions helped the aggregate slightly; their separate effects were not isolated |
| Can a higher encoder LR improve the cropped model? | V3 A 0.669418 versus B 0.681852 | B was selected; comparison includes a hardware difference and is single-seed at this stage |
| Should lower garments use full-image context? | C upper-only crop policy 0.679671 versus B 0.681852 | No aggregate improvement in the recorded run |
| Is full image enough? | V3 D 0.668343 versus B 0.681852 | Cropping helped the aggregate in these runs, despite remaining localization failures |
| Is earlier B's result highly seed-specific? | Three seeds: mean 0.681726, sample SD 0.001453 | Small observed variation across these three seeds; not a guarantee for Final B or new datasets |
| Will a different encoder win under the retained protocol? | ConvNeXt V2 Tiny 0.672538 versus Final B 0.686401 | The tested replacement did not win; this does not rule out other preprocessing or tuning |
| Does attention improve the aggregate? | 0.675085; RGB MAE 30.21 versus 32.77 | Better color error in this run came with worse aggregate F1 |
| Does GradNorm help? | 0.669136 | No aggregate gain for this tested configuration |
| Can attribute sampling fix long-tail detail? | 0.682109 aggregate; trouser length improved, fabric degraded, leg improvement small | Task trade-offs remain; hardware/precision differences prevent an isolated sampler-only conclusion |
| Do calibrated thresholds help B? | Published cross-fit result did not improve total F1 | Retain default threshold 0.5 |

Sources: [V3](../../reports/v3_20261212/results_and_analysis.md), [Final B](../../reports/final_B_20261212/README.md), [seeds](../../reports/v3_multiseed_20261212/summary.csv), [encoder](../../reports/improvement_encoder/README.md), [attention](../../reports/improvement_attention/README.md), [GradNorm](../../reports/improvement_gradnorm/README.md), [sampling](../../reports/attribute_sampling/README.md). The last color/leg experiments are intentionally not summarized without verified outputs.

## Useful engineering contributions to explain

**Classical baseline cost:** earlier optimization was slow and silent. Feature caching and SGD-hinge heads reduced repeated work and exposed progress. Describe the algorithmic change, not a universal speedup factor: cold-cache work, hardware and convergence limits differ.

**Effective-batch loss:** a nominal batch size of 32 is insufficient if masked objectives are independently averaged in micro-batches. V3 uses one set of valid-target denominators for the entire accumulation window. This is a concrete correctness improvement beyond simply reducing micro-batch size to fit GPU memory.

**Stable inputs after interruption:** crop file compression/metadata can change without changing pixels. Pixel/input manifests and protocol checks distinguish encoding differences from changed training inputs. A historical run without those proofs cannot retrospectively be declared pixel-identical. Genuine changes require a new run identity; guards must not be disabled just to resume.

**Seed separation:** the source router stays at seed 423, while the new attribute model can use 466 or 2026. Otherwise changing a seed may also select a different upstream checkpoint and invalidate the intended comparison.

**Frozen-cache RNG issue:** historical frozen-feature cache construction consumed random state before head initialization. Warm and cold caches could therefore initialize heads differently even with the same requested seed. V3 preserves RNG around feature extraction. The old frozen hyperparameter bars may illustrate historical runs but must not be presented as clean causal hyperparameter effects. The fine-tuned LR trial does not use that frozen-feature cache path. See [training limitations](../training_issues.md).

## Defensible answers for presentation questions

- **Why macro-F1?** Rare labels matter; accuracy can be dominated by common labels. Also show support and coverage because unsupported classes are not evaluated equally.
- **Why is fabric weaker?** It is a visible-appearance target with ambiguity and class imbalance. The results establish weakness, not a single proven cause. Concrete leg details are a separate improvement priority.
- **Why can cropping hurt color and detail together?** Selecting the wrong garment changes the input for every head. Better box confidence does not prove correct target identity. Use an actual saved wrong-target example.
- **Why not make a claim about 75% overall accuracy?** The project reports different metrics. Final B type accuracy is 78%, while attribute selection macro-F1 is about 68.64%; neither replaces the other.
- **Did bigger architecture solve it?** The tested encoder change did not; its retained preprocessing and training settings limit the conclusion.
- **Can this classify a leather jacket?** Jacket is outside the six-class scope, even though leather-like appearance exists as an attribute. Unsupported types can be forced toward known categories; do not demonstrate this as supported jacket recognition.
- **What remains uncertain?** Annotation ambiguity, long-tail coverage, retailer/presentation shift, wrong-target crops, repeated validation selection and the unverified final color/leg results.

Distinguish measured results, plausible explanations and future proposals in the final report. Do not claim that every bug fix or data correction has already improved trained weights.
