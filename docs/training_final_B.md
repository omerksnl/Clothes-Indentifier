# Final B handoff

## Scope and implementation

Use `notebooks/Training_Colab_Final_B.ipynb` after Bora completes the data handoff.
The notebook reads his actual CSV/pin from
`reports/final_training_prep_20261212/` (commit1458fd124), currently10,174 training
IDs at data commit882622df6a3606b59ff4d503c80cccdc8f1d1605.
The final wrapper reuses the V3 objective and automatic V2 router without editing
the historical training modules. No local training, detector inference or paid API
belongs to this preparation task.

- [x] Add strict manifest/source/cache checks and incremental crop preparation.
- [x] Add isolated final B training, validation and downloadable demo artifacts.
- [x] Write the Colab cells and document the data contract.
- [x] Check Python/notebook structure only; do not launch local ML workloads.

Preparation validation was limited to AST parsing of the new module and all8
notebook code cells. No ML imports/inference, GPU jobs, training or runtime tests
were executed locally. Runtime validation belongs to Emir's Colab execution after
Bora's reviewed manifest arrives; successful end-to-end training is not yet claimed.

## Bora's data contract

No manual JSON conversion is needed for the delivered CSV: `build-manifest`
loads its pinned labels, checks its LF-canonical CSV digest, computes groups,
and combines training records with the source run's original held-out order and
the archived d700aea20 annotation targets. Source run `photo_ids.json` is also
required. The resulting Drive JSON has this schema:

Generated `final_manifest.json` uses repository-relative image paths:

```json
{
  "schema_version": 1,
  "dataset_commit": "FULL_40_CHARACTER_DATA_COMMIT",
  "review_complete": true,
  "grouping_complete": true,
  "records": {"train": [], "validation": [], "test": []}
}
```

Each record uses the existing grouped `experiment_data.load_records` representation:
`photo_id`, `image_path`, original-image `sha256`, `targets`, `verified`,
`team_reviewed`, `group`, `source`, `presentation`, `labeler`, `stratum`
(retain other metadata). Obtain the groups with `group_records` before export.
Do not fabricate a review flag. Train contains only accepted, reviewed images.
Validation and test retain the original 300/300 records, order, images and encoded
targets from snapshot `d700aea20e5085509acdc27f5e06c7c0ae83a650`.
Do not generate their targets from corrected current labels. Their combined
signature must equal the frozen box protocol's `heldout_sha256`.
The fixed signature is
`6a140e2f4fbcb98718d437b96082e6867c7868976fcced89da617da034080ec6`.
Grouping must cover product/gallery/perceptual relatives before export; the wrapper
also rejects repeated IDs/hashes and cross-split groups. It cannot establish visual
independence from an arbitrary group string alone.

The manifest is intentionally a gate: pending review does not become approved
because a notebook exists. A schema/duplicate audit does not establish annotation
cross-review. If accepted training IDs have no matching current review evidence,
the notebook stops before detector/training work; Bora must finish and pin that
evidence rather than setting a notebook bypass flag.

At this handoff, none of the1,799 `new_1800` training IDs has a stored per-photo
review fingerprint in `review_status.json`; the existing8,975 fingerprints were
preserved. Bora's latest report documents schema/duplicate checks, not new
annotation cross-review evidence. This is a data readiness blocker, not a reason
to mark those records reviewed in the training code. The updated review evidence
and data pin must be delivered before training starts.

## Emir's inputs and execution

Use an L4 if available; A100 and T4 are supported. Micro-batch defaults to4,
effective batch32, epochs25, patience5, encoder LR3e-5, head LR1e-3, decay1e-4.
L4/A100 use BF16; T4 uses the existing automatic FP16 fallback. Record the actual
environment instead of replacing Colab's CUDA Torch stack to imitate an old run.
The previous three-seed environment is recorded in
`reports/v3_multiseed_20261212/multiseed_report.md`.

Supply the source 8K seed423 router directory (`run.json`, `best.pt`, `photo_ids.json`),
completed automatic V2/B-v2 `boxes.json`, original seed423 B `input_manifest.json`,
and a new final output directory.
The notebook checks source and manifest/cache hashes before preparing images.
Only absent train/validation entries are detected; existing matching boxes are
copied to a new cache and never regenerated. Test images are not cropped or scored.
Validation RGB pixels and targets must match the old input proofs before detector
work. Reused training crop pixels must also match before training; corrected
training labels may differ. Pillow12.0.0 is retained from the three-seed environment.
Automatic routing uses predicted probabilities, not reference garment types or
manual demo boxes.

Run setup → preflight → crop preparation → train → validation → export.
Keep the output and TAG for interrupted-run continuation; a completed run is
reused. A new dataset/settings/code signature requires a new output/TAG. Do not
rename old checkpoints or bypass a mismatch. The trainer reports resumed epoch
and GPU/precision. It initializes from ImageNet only for a genuinely new run.

Validation saves per-feature scores/confusion matrices, source/presentation/type
breakdowns, predictions and a visual error gallery. It uses thresholds0.5.
Optional old-B comparison requires exactly the same validation IDs and references.
It compares a larger-data model to the older B; it does not isolate data quantity
from changes in corrected training labels.

The ZIP contains the final B weights/config, learning history, summary, input
manifest, validation files and box protocol. Checkpoints stay on Drive, outside
Git. Keep `last.pt` on Drive for resume. Share an actual download URL with Ömer;
the existing seed423 handoff report currently lists only a MyDrive path, with its
public/shared link still pending. Nobody should claim that link is already shared.

Only after the final model/settings are fixed should the independent final test
be scheduled separately. This notebook has no test or API action. Ömer then loads
the new `best.pt` + `run.json` into the demo crop-model slot, retains the same
source router, and tries photos before report/slides are finalized.
