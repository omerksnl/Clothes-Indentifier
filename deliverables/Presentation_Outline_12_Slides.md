# Clothes-Identifier — 12-slide presentation outline

English working draft. Target speaking time: 11 minutes. The content below is an outline, not a finished slide deck.

## Slide 1. Multi-Attribute Clothing Recognition
Target time: 30 seconds

- Predict one target garment’s category, visual attributes, and colors.
- Compare classical features, frozen features, fine-tuning, and a GPT vision model.
- Ömer Kaan Şanal, Emir Öztop, Metin Bora Baysal.

**Speaker cue:** Introduce the task and the central comparison. Do not read the full attribute list.
**Suggested visual:** One product photo with a short sample attribute table; use a real model prediction in the final deck.
**Evidence:** Project proposal; report sections 1 and 3.

## Slide 2. What does the system predict?
Target time: 50 seconds

- Six garment categories; one main target per image.
- Separate heads for visible attributes, applicability, color presence, and RGB.
- Unknown and not applicable are different; fiber composition is outside the visual task.

**Speaker cue:** Use a shirt and trousers to explain why different attributes apply to different items.
**Suggested visual:** Simple image → shared encoder → attribute heads diagram.
**Evidence:** Training vocabulary and report sections 2–4.

## Slide 3. Data collection and annotation
Target time: 60 seconds

- Current shared set: 9,000 selected, 8,975 labeled, 25 excluded.
- Reported 8K snapshot: 8,983 labeled; later corrections remain separate.
- AI-assisted labeling and team cross-review; person-worn photos are included.

**Speaker cue:** Explain the source/review workflow and say explicitly that AI review is not exhaustive human verification.
**Suggested visual:** Three representative images: single product, person-worn, and multi-image presentation.
**Evidence:** Annotation index; frozen experiment snapshot.

## Slide 4. Fixed evaluation and interpretable metrics
Target time: 55 seconds

- 300 validation + 300 test photos, 50 per category in each set.
- Product grouping and duplicate checks reduce leakage.
- Attribute macro-F1, type accuracy, exact fields, and RGB error answer different questions.

**Speaker cue:** Explain why a score from 100 photos cannot be compared directly with one from 300. State that inspected test results are historical development evidence.
**Suggested visual:** Split diagram and short metric definitions.
**Evidence:** Report sections 2 and 4.

## Slide 5. The four proposal approaches
Target time: 55 seconds

- Classical: HSV/HOG/LBP descriptors with linear heads and RGB regression.
- Frozen and fine-tuned ResNet-50 share the same encoder family and heads.
- GPT-5.4 mini v2 is zero-shot; existing answers are reused.

**Speaker cue:** Emphasize what is learned in each approach. Frozen means the encoder stays fixed.
**Suggested visual:** Four-row comparison table with representation and learned components.
**Evidence:** Report section 3; archived 3K protocol.

## Slide 6. Training design
Target time: 60 seconds

- 384-pixel letterbox inputs; ImageNet normalization; horizontal flips.
- Heads first, then layer4, then full encoder; no color jitter.
- AdamW, effective batch 32, up to 25 epochs, patience 5; select checkpoints on validation.

**Speaker cue:** Explain masked labels and why colors are not distorted by augmentation. Keep optimizer details brief.
**Suggested visual:** Three-stage unfreezing timeline plus a compact settings box.
**Evidence:** Training code and report section 4.

## Slide 7. More data did not improve every model
Target time: 60 seconds

- 3K → 5K → 8K fine-tune test F1: 0.6123 → 0.6396 → 0.6311.
- Fine-tuning is the strongest local approach at each scale.
- Historical reference and environment changes prevent a crop- or size-only causal claim.

**Speaker cue:** Show all three local methods. Do not say that the 8K run universally outperformed 5K.
**Suggested visual:** Use the three-scale results table from report section 5; label it historical 300-photo test.
**Evidence:** 3K archive and executed 5K/8K notebooks.

## Slide 8. GPT and fine-tuning are close on the same 100 photos
Target time: 80 seconds

- 3K fine-tune macro-F1: 0.6275; GPT v2: 0.6317.
- Type accuracy: fine-tune 77%, GPT 61%; frozen has the lowest RGB error.
- This is a small diagnostic comparison, not evidence of a decisive overall winner.

**Speaker cue:** Show all four methods in a table. Explain the excluded first API batch and why the corrected rerun is not an untouched confirmatory test.
**Suggested visual:** Common-100 table: F1, type accuracy, RGB MAE. No 300-photo scores in this table.
**Evidence:** reports/experiments_3k_20261207/comparison.csv.

## Slide 9. Finding the garment before predicting attributes
Target time: 60 seconds

- Source type model → Grounding DINO box → new ResNet-50 attribute model.
- V2 adds separate queries and crop checks; uncertain cases keep the full image.
- V3 A corrects effective-batch loss: validation F1 0.6611 → 0.6694.

**Speaker cue:** Explain why V2 crop tightening alone did not improve F1, then introduce the loss correction. The verifier is not independent ground truth. A is locally checked; B/C/D in the next slide are peer-reported and still need raw-artifact verification.
**Suggested visual:** Pipeline diagram, two real image/crop examples, and three validation scores.
**Evidence:** Local v2 report and validation CSVs.

## Slide 10. V3: learning rate, context and thresholds
Target time: 70 seconds

- Validation F1: A 0.6694; B 0.6819; C 0.6797; D 0.6683. B is the current candidate.
- B/C/D share the reported L4 setup; A used RTX 4050. One seed, raw audit pending.
- Cross-fitted thresholds: B 0.681852 → 0.681622; keep default 0.5 thresholds.

**Speaker cue:** A/B changes LR but also GPU, so do not call it a fully controlled LR effect. The historical same-setup full-image encoder-LR study was 0.644045 → 0.676854. C/D are input-policy controls at 3e-5. Extra seeds and raw B/C/D records remain pending; no significance claim.
**Suggested visual:** A/B/C/D table with GPU labels and a small default-vs-crossfit comparison.
**Evidence:** reports/v3_20261211/; reports/v3_20261212/; docs/training.md.

## Slide 11. Demo and limitations
Target time: 45 seconds

- Gradio implementation and Colab launcher are committed; real B-model integration is pending.
- Current limits: AI-reviewed labels, one seed, rare classes, and target ambiguity.
- B/C/D raw-artifact checks and seeds 466/2026 are not yet complete.

**Speaker cue:** The current adapter checks crop protocol version 2; V3 uses version 3. Emir must add and verify B support without changing the run metadata to bypass checks. Show a real B screenshot only after that test; keep the technical guard detail in notes.
**Suggested visual:** Reserved space for the final real-model demo screenshot; no fabricated outputs.
**Evidence:** Demo teammate’s verified delivery; report sections 7–8.

## Slide 12. Contributions and takeaways
Target time: 35 seconds

- Ömer: training workflow, V3 loss/RNG corrections, local A, and report integration.
- Bora: initial error analysis, gallery tool, Gradio implementation and Colab launcher.
- Emir: reported B/C/D Colab runs and threshold analysis; B-demo integration is pending.
- Takeaway: B is the current candidate; repeated-seed and raw-artifact verification are still required.

**Speaker cue:** Base completed contributions on recorded commits. Bora’s new extra-seed assignment and Emir’s new B-demo assignment are not completed work. Acknowledge AI assistance and end with the current result plus its evidence limits.
**Suggested visual:** Three concise contribution rows and a one-sentence conclusion.
**Evidence:** Recorded commits, review files, and final task deliveries.
