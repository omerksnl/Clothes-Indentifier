# Multi-Attribute Clothing Recognition — Final Report Update (15 December 2026)

This document consolidates all verified experimental, data, and demo milestones completed after the 12 December 2026 working draft (`deliverables/Clothes_Identifier_Report_Draft.docx`), ready to be integrated into the final report and presentation before the 18 December 2026 submission.

All validation scores below are measured on the **exact same fixed 300-photo validation split** (`heldout_sha256: 6a140e2f...`, 50 photos per garment class). The 300-photo held-out test set remained untouched throughout development.

---

## 1. Dataset Expansion and Cross-Review (10.8K Pool → 10,169 Valid Training Photos)

- **Pinned data commit:** `85317e74487cf5c55961223a07f2b39b1c80110d` (`reports/final_training_prep_20261212/`).
- **Review provenance:** All `10,769` labeled photos (`10,169` train + `300` validation + `300` test) have verified per-photo cross-review fingerprints in `data/etiketli/review_status.json` (`31` total excluded records with documented reasons).
- **Zero held-out leakage:** `0` `photo_id` overlap, `0` `product_id` overlap, `0` exact SHA-256 duplicates, and `0` perceptual near-duplicates (`RGB64 MAE<=3`, `frac(>12)<=0.01`) between the new 1.8K round and the 600 held-out photos.

---

## 2. Controlled Experiment Progression (Fixed 300 Validation)

| Stage / Experiment | Backbone / Policy | Train Photos | Val Macro-F1 | Type Acc | Exact Match | RGB MAE ↓ | Key Takeaway |
|---|---|---:|---:|---:|---:|---:|---|
| Full image 8K | ResNet50 / `full_image` | 8,383 | 0.645101 | 78.00% | 25.33% | 33.615 | Full-image baseline |
| Legacy V2 | ResNet50 / `v2` crops | 8,383 | 0.661123 | 79.33% | 30.67% | 33.002 | Localization helps (`+0.0160`) |
| V3 A (`lr=1e-5`) | ResNet50 / `v2` + V3 loss | 8,383 | 0.669418 | **80.00%** | **34.00%** | 33.375 | Effective-batch loss fix (`+0.0083`) |
| V3 B (`lr=3e-5`, 3 seeds) | ResNet50 / `v2` + V3 loss | 8,383 | `0.6817 ± 0.0015` | `78.33 ± 2.65%` | `33.00 ± 2.52%` | `32.69 ± 0.57` | LR gain confirmed across seeds 423/466/2026 |
| V3 C (`upper_only`) | ResNet50 / upper crop only | 8,383 | 0.679671 | 79.67% | 32.00% | 33.603 | Lower-body full context did not beat B |
| V3 D (`full_image`, `3e-5`) | ResNet50 / `full_image` | 8,383 | 0.668343 | 76.67% | 25.33% | 33.723 | Confirms V2 crop value (`-0.0135` vs B) |
| **Final B (`final_B_reviewed_v1`)** | ResNet50 / `v2` (384px) | **10,169** | **0.686401** | 78.00% | **34.00%** | 32.767 | Expanded reviewed data (`+0.0045` vs old B) |
| Ablation 1: ENCODER | ConvNeXt V2 Tiny (384px) | 10,169 | 0.672538 | 77.00% | 30.33% | 34.489 | Negative (`-0.0139`); slower (`53.7 min`) |
| Ablation 2: ATTENTION | ResNet50 + Spatial Attn | 10,169 | 0.675085 | 76.33% | 32.67% | 30.208 | `decoration +0.0486`, RGB `-2.56`, but `fabric -0.1141` |
| Ablation 3: GRADNORM | ResNet50 + GradNorm (12) | 10,169 | 0.669136 | 78.33% | 33.33% | 32.976 | Negative (`-0.0173`); `decoration` weight drifted `1.0 → 3.3` |
| **Detail 576 (`detail_resolution_576`)** | **ResNet50 / `v2` (576px)** | **10,169** | **0.691128** | 76.33% | 30.67% | 31.275 | **Best overall F1**; `fabric +0.0923`, `decoration +0.0580` |
| **Color Branch (`arch_spatial_rgb_label18`)** | Frozen Final B + `SpatialRGBColorBranch` (L1) | 10,169 (+18 fix) | 0.686401 *(0 drift)* | 78.00% | 34.00% | **20.104** | **`-12.66` RGB MAE (`-38.6%`)**, zero non-color drift |
| **Leg Branch (`ctrl_linear_leg41_crop257`)** | Frozen Final B + isolated `leg_shape` head | 2,665 (+41/+257) | **0.688743** | 78.00% | 34.00% | 32.767 | **`leg_shape` F1 `0.5519 → 0.5800` (`+0.0281`)**, zero non-leg drift |

---

## 3. Key Scientific Findings (Including Negative Results)

1. **Resolution bottleneck on fine details (576px):** Although `0%` of source crops have native long side `>= 576px` (median `404px` train / `427px` val), training at 576px preserved native detail lost at 384px and gave ResNet50 `layer4` an `18×18` spatial grid (vs `12×12`), yielding **`+0.0923` on `fabric_appearance`** (`0.4229 → 0.5152`), **`+0.0580` on `decoration`** (`0.4552 → 0.5132`), and **`0.691128` total Macro-F1** (trade-off: `neckline_shape -0.1250`, 2.1× training time).
2. **Modular branch improvements beat end-to-end architectural swaps:** Replacing the backbone (`ConvNeXt V2 Tiny`), adding global spatial attention, or adding `GradNorm` all hurt total Macro-F1 (`-0.011` to `-0.017`). In contrast, **isolating and improving specific branches on the frozen Final B backbone** yielded massive, zero-regression gains:
   - `SpatialRGBColorBranch` + L1 loss cut **RGB MAE by 38.6%** (`32.767 → 20.104`, 232/300 photos improved).
   - Isolated `leg_shape` head + 41 label fixes + 257 crop repairs raised **`leg_shape` F1 by `+0.0281`** (`0.5519 → 0.5800`).
3. **Multilabel threshold calibration (`thresholds_v3.crossfit`):** 5-fold cross-fitting on B did not improve total Macro-F1 (`0.681852 → 0.681622`), so default `0.5` thresholds are retained.

---

## 4. Production Demo Application (React + FastAPI)

- Migrated from Gradio to a responsive **React + FastAPI** web application (`app/demo.py`, `app/frontend/src/App.jsx`, `app/inference.py`, `app/presentation.py`).
- **Guided crop workflow:** Automatic V2 detection → candidate approval/rejection → 2-corner manual crop fallback → attribute & color analysis.
- **UX polish (15 Dec 2026):** Added clipboard image paste (`Ctrl/Cmd+V`), keyboard shortcuts (`Enter` to confirm/analyze, `Escape` to close lightbox), live elapsed timer during detection/analysis, 1-click Turkish summary copy ("Özeti kopyala"), and washed-denim CIELAB color anchors for accurate jeans color naming.
