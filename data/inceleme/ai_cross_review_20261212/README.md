# Visual AI cross-review — round20261212

All **1,799 initially accepted new photos** were actually viewed in fresh AI
contexts (600 Omer,599 Bora,600 Emir). The original first-pass annotation files
are preserved. This is a second AI pass using the same model family, not
human verification or an independent-model benchmark.

- 450 actual feature/coordinate/photo corrections across 430 photos.
- 5 further invalid/ambiguous targets excluded.
- Current shared data: 10,769 labeled, 31 excluded.
- Earlier AI fingerprints preserved; frozen held-out rows unchanged.
- No training, GPU inference, paid APIs or source-image changes.

`coverage.jsonl` records every viewed photo, page, decision and reason.
The compact scope `all_visual_labels` covers garment type, neckline, collar,
sleeves, pattern, decoration, hood, fabric appearance, leg shape/length,
pleats, waist closure, presentation and view. `color_points` covers target-surface
color references. Fit/fiber percentages were not visually relabeled. Geometry
was spot-checked on affected features, not exhaustively audited.

All proposed color-point corrections were separately rendered with the exact new
markers and visually checked. Root review sampled12 cases and resolved three
ambiguous targets with original photos/product context; faulty proposals were
corrected before integration. `changes.csv` records old/new labels and coordinates.
Uncertain visible properties remain masked rather than invented. A two-jogger set
with no unique target was excluded; source-confirmed tucked shirt/Tshirt separates
were retained.

AI-reviewed rows retain `needs_review` for human-verification semantics.
Training acceptance uses matching per-photo AI cross-review fingerprints.
Do not call these labels human-verified.

An additional37 prior training photos with stale review fingerprints were
visually re-reviewed (36 kept, one presentation correction). Their previous
hashes are preserved in prior_fingerprint_history.json; all other earlier
fingerprints remain unchanged. This group contains no held-out photos.

Root target resolutions are in root_resolutions.json. Source-confirmed plush
sweatshirt, slim joggers and long knitwear were retained: front opening, tight
fit or a long hem alone is not proof of an out-of-scope garment. Two multi-item
sets without a unique target were excluded consistently.
