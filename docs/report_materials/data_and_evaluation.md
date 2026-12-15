# Dataset, scope and evaluation contract

## Dataset card for the reported Final B snapshot

| Item | Scope |
|---|---|
| Selected / accepted / excluded photographs | 10,800 / 10,769 / 31 |
| Training / validation / test | 10,169 / 300 / 300 |
| Main types | T-shirt, shirt, trousers, sweatpants, sweater, sweatshirt |
| Jacket or biker-collar class | Neither is a dedicated modeled class |
| Fabric target | Visible appearance, including `leather_like`; not verified fiber composition or genuine/faux leather identification |
| Predicted discrete fields | 10 categorical + 2 multilabel attributes, with applicability |
| Color target | Up to three garment-area-ranked RGB colors and their presence |
| Metadata not predicted by the attribute model | Fit, presentation, image view and material composition |
| Retail sources in final training | LC Waikiki, Mango, Koton, DeFacto, Loft |
| Training presentation | 7,782 on-person; 1,199 product-only; 1,182 flat lay; 5 unknown; 1 hanger |
| Category labels missing in training | 13; do not manufacture a category for them |

This describes the frozen Final B training snapshot. Subsequent training-label/crop revisions do not retroactively change trained weights or their scores. Dataset sources: [training manifest](../../reports/final_training_prep_20261212/training_manifest.csv), [preparation report](../../reports/final_training_prep_20261212/README.md), [schema](../../src/annotation/schema.py).

## Missing is different from not applicable

```mermaid
flowchart TD
    A[Reference attribute state] --> K[Known visible label]
    A --> N[Not applicable to this garment]
    A --> U[Unknown / not visible / missing]
    K --> L[Attribute loss + applicability target 1]
    N --> Z[No attribute-class target; applicability target 0]
    U --> M[Mask unknown targets from the corresponding supervised loss]
```

The encoder does not learn an `unknown` category for each attribute. Missing attribute targets are masked. Applicability is a separate prediction; a known reference attribute predicted inapplicable counts as an error during scoring. `none` for decoration is a known absence, not missing data. Regions and RGB points are annotation evidence; the final model is not trained to reproduce their coordinates. Source: [target encoding](../../src/training/experiment_data.py).

## Leakage and identity controls

Multiple photographs of one retail product must not be treated as independent held-out products. Product-family, exact-image and perceptual/identity grouping constrain split preparation. The original 600 held-out IDs remain fixed across data expansion; related new photographs are reserved rather than added to training. The final wrapper verifies training membership, frozen references, review evidence and partition identity.

Perceptual matching is a heuristic. Similar silhouettes alone can create false duplicate chains, so the expanded grouping also checks color differences. Conflicts stop preparation instead of moving existing held-out records silently. These checks reduce leakage risk; they do not prove that every near-duplicate in the scraped pool has been found. Sources: [split code](../../src/training/experiment_data.py), [final manifest checks](../../src/training/final_b.py), [grouping limitations](../training_issues.md).

## What each metric means

| Metric | Meaning | Main caveat |
|---|---|---|
| Garment-type accuracy | Fraction of known reference types predicted correctly, including applicability decisions | Not the same as overall attribute quality |
| Supported-class feature macro-F1 | Mean F1 across classes with reference support for one feature | Unsupported classes are excluded; coverage must be stated |
| Selection macro-F1 | Mean eligible feature macro-F1; feature requires at least two supported labels | Not a single pooled class-level macro-F1 or accuracy |
| All-known-discrete exact match | All evaluated known discrete/applicability decisions correct for an eligible photograph | Stricter than accuracy; excludes RGB regression |
| Ranked RGB MAE | Mean absolute channel error, scaled to 0–255, at known present reference ranks | Rank-sensitive; not a perceptual Delta E metric |
| Color-presence micro-F1 | Whether ranked color slots should be present | Does not measure the accuracy of the RGB values |

Definitions follow [experiment_metrics.py](../../src/training/experiment_metrics.py). In Final B, garment-type accuracy is 0.78, type F1 is approximately 0.7814, selection macro-F1 is 0.6864, exact match is 0.34, RGB MAE is approximately 32.77 and color-presence F1 is 0.80. These are different quantities; do not label 0.6864 as 68.64% accuracy.

## Comparability boundaries

The Final B figures use the fixed 300-photo validation set. Historical notebooks also contain test-set results and a common 100-photo GPT subset. Use a common sample set when comparing the original four approaches; do not put their historical test scores beside Final B validation scores as if they were one controlled leaderboard.

Repeated model selection has used validation. Historical test outputs have also been examined during development; the project must not claim a completely untouched final test. The final training/analysis task did not rerun test or API evaluation. Repeated validation improvements are development evidence, especially when gains are small.

Annotations were assisted by AI and cross-reviewed. Matching review fingerprints establish that recorded review evidence corresponds to the current images/targets; they do not establish universal human verification or perfect ground truth. Fabric appearance remains visually ambiguous; colors depend on illumination, shadows, rank choices and which garment is selected.
