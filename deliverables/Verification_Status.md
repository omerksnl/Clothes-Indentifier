# Reporting verification — 12 December 2026

The English report and 12-slide outline distinguish locally checked results from teammate-reported results. The outline targets 11 minutes.

## Checked evidence

- A's saved configuration and training summary agree with its published run record. Its validation predictions cover the same 300 unique validation IDs as the fixed split.
- A's input manifest, frozen parent crop cache, source checkpoint, and reference-label hashes agree with the saved records. See [verification_status.json](verification_status.json).
- A's macro-F1 is 0.669418. The teammate summary reports B 0.681852, C 0.679671, and D 0.668343; B's reported improvement over A is 0.012435.
- The published summary's counts and threshold-analysis arithmetic are consistent. Cross-fitted threshold tuning changes reported B macro-F1 from 0.681852 to 0.681622, so the default 0.5 threshold remains the reporting choice.

## Evidence still needed

B/C/D raw configurations, checkpoints, predictions, reference/pixel manifests, and cross-fit fold records were unavailable to this audit. The named Drive folder and summary artifacts were not found in the connected account. Their reported scores are included with this limitation; their complete provenance and fold separation are not independently verified.

Only seed 423 is available. Seeds 466 and 2026 are assigned work, not completed results. No mean, standard deviation, or statistical significance is claimed. A ran locally on an RTX 4050; B/C/D reportedly ran on an L4, so timing is not a controlled speed comparison.

The committed demo adapter currently accepts pipeline protocol 2. Integration and verification with the actual B/V3 checkpoint remain pending; the report does not claim a working B demo.

## Contribution evidence

- Ömer: training implementation, local A run, and report integration (including training commit `53d3d992c`).
- Metin Bora: initial error analysis and Gradio/inference work (`7282453c8`, `997109a71`, `bde26063e`, `78d0dbdc5`, `a78befe3e`).
- Emir: published B/C/D Colab results and cross-fit analysis (`a7b86b514`).

Current follow-up assignments are separate from these completed contributions: Bora handles repeated B seeds; Emir handles real B demo integration. Update the report after their artifacts are checked.

## Sources

- [A run record](../reports/v3_20261211/A_run_record.json)
- [B/C/D analysis](../reports/v3_20261212/results_and_analysis.md)
- [Comparison summary](../reports/v3_20261212/summary.csv)
- [B threshold summary](../reports/v3_20261212/crossfit_B.json)

This reporting pass did not run training, inference, or paid API requests, and did not change the training or demo implementation.
