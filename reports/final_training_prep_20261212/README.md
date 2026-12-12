# Final reviewed training data

Data commit: `85317e74487cf5c55961223a07f2b39b1c80110d`. Training manifest: **10,169** records
(8,375 prior + 1,794 new). Held-out validation/test stay300/300.
All1,799 initially accepted new-round photos received a visual AI second pass;
5 additional invalid/ambiguous targets were excluded.
Current totals: 10,769 labeled, 31 excluded,10,800 selections.
No human verification is claimed.

The previous schema/duplicate audit remains in Git history. Review coverage,
changes and limits: [review report](../../data/inceleme/ai_cross_review_20261212/README.md).
Old review fingerprints and all held-out labels are preserved. Photo membership
only shrank; no images or products were added/swapped during this review.
The previous new-round overlap audit therefore still applies. Final Colab
preflight checks current groups and frozen pixel/target proofs again.

LF-canonical training manifest SHA-256: `a876e752a2b4ca47d6ca3d23d92f6a92ee927e60c3205492b0bc571400e0672e`.
See `manifest_pin.json` for current class/source/presentation counts and review digest.
Use the latest final notebook with its fresh reviewed output directory; do not
reuse an execution lock created with the earlier unreviewed pin.
