# Recorded environment and run identity

This is the environment recorded in the delivered Final B handoff, not the current local demo environment or a fresh installation. Raw evidence is in [final_B_run_evidence.json](final_B_run_evidence.json).

| Item | Recorded Final B value |
|---|---|
| Platform | Google Colab; Linux/GCC Python build |
| GPU | NVIDIA L4, 22.034 GiB total device memory |
| Python | 3.13.18 |
| PyTorch | 2.14.1+cu130 |
| torchvision | 0.29.1+cu130 |
| NumPy / Pillow | 2.4.6 / 12.0.0 |
| Transformers | 4.57.3 |
| scikit-learn | 1.6.1 |
| Detector | `IDEA-Research/grounding-dino-tiny` |
| Training / source-router seed | 423 / 423 |
| Image size / dropout | 384 × 384 / 0.2 |
| Effective / micro-batch | 32 / 4 |
| Precision | BF16 |
| Optimizer | AdamW |
| Encoder / head learning rate | 3e-5 / 1e-3 |
| Weight decay | 1e-4 |
| Epoch limit / patience | 25 / 5 |
| Completed / selected epoch | 13 / 8 |
| Training wall time | 2140.1 seconds, approximately 35.7 minutes |
| Recorded peak allocated VRAM | Approximately 0.925 GiB; not total GPU/process memory |
| Multilabel/presence threshold | 0.5 |

The `+cu130` suffix identifies the Torch package build; the evidence does not establish the host NVIDIA driver version. No driver version is inferred. Broad repository dependency ranges are installation constraints, not proof that historical runs used identical packages. The current Gradio/FastAPI/Starlette pins belong to the web application, not this training result.

## Run identity

- Tag: `final_B_reviewed_v1`.
- Data commit: `85317e74487cf5c55961223a07f2b39b1c80110d`.
- Code commit: `854c313f70326b53eaa080288bdfdeff53aaa25a`.
- Frozen source snapshot: `d700aea20e5085509acdc27f5e06c7c0ae83a650`.
- Source-router checkpoint SHA-256: `f33b6791d303baa1283670fa2d7273c4cc8d57bd7e24b9742c0b05d998fd412d`.
- Delivered archive SHA-256: `4dfbe28516fbaad11857b1a7c1f548660fd5e97a722e2d99ba71e998269eb20b`.
- Final training membership: 10,169; validation: 300; test: 300.

**Metadata caveat:** the delivered `run.json` retains inherited `actual_train_size: 8383`, while the final wrapper records `train_count: 10169`. The delivered `final_manifest.json` contains 10,169 training records and is the membership authority for this final run. Do not copy the inherited field into the report or silently rewrite the original run file. Both fields and manifest counts are retained in the evidence export.

## Comparisons that need environment notes

V3 A ran on an RTX 4050 laptop GPU; B/C/D ran on L4. Attribute sampling used T4/FP16/micro-batch 1; Final B used L4/BF16/micro-batch 4. Their wall times are not a hardware-controlled algorithm-speed comparison. T4 generally follows the FP16 path in this project's hardware profile; L4/A100 can use BF16. A high-RAM CPU session does not provide a GPU.

For seed repetitions, keep source seed 423 and change only the new attribute-training seed. Earlier B seeds 423/466/2026 are a repeatability study of the earlier model; they are not multiple Final B repetitions. The recorded sample SD describes those three runs and is not a confidence interval for deployment performance.

## Evidence to retain for any new final result

Keep `run.json`, hardware record, history, training summary, validation predictions/metrics, training membership, split IDs, crop/input manifest and protocol hashes. Keep large weights in the shared model area. A notebook screenshot alone cannot establish the exact data or model state. Credentials and `.env` contents are never evidence to publish.
