# Report and presentation material

Evidence collected on 15 December 2026. These are reusable technical notes, diagrams and short excerpts, not a replacement report or additional slides. All material is in English so it can be adapted to either course.

| Material | What it supports | Best destination |
|---|---|---|
| [Method and code excerpts](method_and_code.md) | Original four approaches, final pipeline, shared heads, masked loss and fine-tuning schedule | Methods section; one architecture slide |
| [Recorded environment](environment.md) | Actual Final B packages, GPU, hyperparameters, seed separation and run identity | Reproducibility table; report appendix |
| [Data and evaluation contract](data_and_evaluation.md) | Split membership, missing labels, duplicate protection, metric definitions and limitations | Dataset and evaluation sections |
| [Experiment reasoning](experiment_reasoning.md) | Why each change was tried, what happened and what the evidence supports | Ablation/discussion section; presentation notes |
| [Visual collection](../figures/README.md) | Annotation interface, distributions, learning curves, confusion matrices and error examples | Dataset, results and error analysis |

## Additional material worth including

- **One annotated record:** pair the Label Studio screenshot with a small table of garment type, leg shape, dominant color and missing-label states. Explain that region evidence and image-level targets are different; do not present an incomplete historical screenshot as a fully reviewed record.
- **A difficult-versus-easy example:** show a single-product photograph alongside an on-person image with multiple garments. Explain target ambiguity and occlusion, not just whether the model is correct. Use saved examples with photo IDs, not new predictions invented for a slide.
- **A compact model card:** six supported types, excluded jacket class, visible fabric appearance rather than fiber composition, ranked RGB outputs, and expected failure cases. The scope table in the evaluation note provides this material.
- **A decision table with negative results:** keep encoder, attention and GradNorm outcomes alongside the chosen model. This demonstrates hypothesis testing rather than reporting only successful experiments.
- **A reproducibility example:** show how one checkpoint is tied to data commit, source-router hash, crop manifest, training seed and environment. The environment note contains a real record; a full terminal dump is unnecessary.
- **A short engineering lesson:** effective-batch loss normalization, persistent crop identity, and separating the router seed from the training seed are meaningful implementation contributions. Use one short excerpt rather than a full notebook cell.
- **A limitations box:** long-tail classes, visually ambiguous fabric, multiple garments, reused validation and hardware differences. Support it with the per-feature F1 and leg confusion figures.
- **Team contribution evidence:** map each member to concrete data reviews, experiments, implementation or report work using commits and delivered outputs. Ask the team to confirm ownership before publishing names; do not infer authorship from who ran an AI session.
- **A final artifact inventory:** code/notebook entry points, weight download, source model, small result files and split/protocol hashes. Keep credentials and `.env` contents out of reports and screenshots.

## Presentation selection

For a 10–12 minute talk, architecture + dataset/annotation + experiment reasoning + main results + limitations are the useful visual story. Put package versions, extra confusion matrices, exact code and artifact hashes in the report/appendix. Speaker notes can hold concise explanations of masking, frozen encoders and RGB error.

The last color/leg experiments must be incorporated only after their delivered results are verified. This collection does not imply those experiments have finished or improved the model. Demo screens remain outside this collection.
