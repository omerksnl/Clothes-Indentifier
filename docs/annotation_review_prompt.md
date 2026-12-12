# Annotation review

Use the [labeling guide](data_labeling.md) and [visual reference](etiketleme_rehberi.png). The authoritative working tables are in `data/etiketli/`; owner directories are delivery views, not separate datasets.

1. Define the photo IDs to review from `selection.csv`. Check the current labels and review coverage before repeating completed work.
2. Open each photo before changing a visual label. Preserve correct labels. Retailer metadata and statistical flags are supporting evidence, not substitutes for the image.
3. Record visible garment type, neckline, collar, sleeve/leg details, pattern, decoration, hood, and fabric appearance using the allowed schema values. Fit and fiber percentages come from source records.
4. Distinguish unknown, not visible, not applicable, and known absence. Never infer a hidden feature's absence or force a garment class to match a collection quota.
5. Sample representative colors from the garment, avoiding skin and background. Coordinates are percentages of the original image. Inspect small or ambiguous details at full resolution.
6. Check exclusions as well as accepted photos. Record a reason for ambiguous targets or unusable images instead of fabricating labels.
7. Preserve original deliveries and annotation origin, model, reviewer, and per-photo target fingerprints. Record the actual scope of visual review; an AI review is not human verification.
8. Merge corrections by photo ID, preserving other records. Validate allowed values, unique selections, accepted/excluded accounting, and matching review fingerprints before a new training snapshot.

The current selection contains 10,800 photos: 10,769 accepted and 31 excluded. [Latest review evidence](../data/inceleme/ai_cross_review_20261212/README.md) records coverage and corrections. Private Label Studio task/prediction exports are operational files; reviewed CSVs and evidence remain versioned.
