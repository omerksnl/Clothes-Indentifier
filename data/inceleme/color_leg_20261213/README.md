# Color and leg-shape training-label review

The review corrected 59 training photographs: 18 color targets and 41 leg-shape targets. Of the leg corrections, 35 now use `cuffed` for visible elastic/ribbed ankle cuffs, five use `not_visible` because the photograph does not show the lower leg/hem, and one uses `unknown` because tightly folded seated legs do not support a confident shape decision. The annotation guide defines straight sweatpants as having no ankle elastic/ribbing. Enlarged review of 15 other leg candidates retained their original labels: plain/folded hems and narrowing silhouettes are not automatically elastic cuffs.

Color corrections move points from skin, background or a different garment onto the target garment, remove unrelated samples, and preserve contiguous priorities. RGB values were sampled from the unchanged source image at the recorded percentage coordinates. Different colors were retained where visible, including contrasting sleeve panels, collar trim and print. Light/shadow differences were not systematically merged.

## Coverage and limitations

- Numeric/image-hash checks covered all 10,169 training photographs. Before correction, stored RGB values matched their recorded pixels; this did not mean those pixels belonged to the garment.
- Contact-sheet screening covered all 2,927 training photographs with a leg-shape state other than `not_applicable`, 258 color geometry/masking candidates, 1,608 warm-color candidates, and 444 near-white candidates. These screens overlap: 4,663 distinct photographs were viewed.
- Suspect cases were enlarged before correction. Contact-sheet screening is not an exhaustive full-resolution audit of every color target or every regional annotation. This is AI review, not human verification.
- One pre-existing masked/unknown color record was retained; missing color supervision is not a numeric RGB error.
- All 600 validation/test photographs, other feature targets, image bytes and baseline crop boxes were preserved. No model training, test evaluation or paid API request was run.
- Follow-up visually adjudicated every record in the 258-photo color/crop screen: all 257 original outside-point flags plus the masked-color photograph. One original flag was resolved by correcting the annotation point while retaining a valid crop. The remaining 256 original flags and the masked-color photograph have reviewed full-image training fallbacks, totaling 257 crop repairs. There are zero unadjudicated cases in this list; this is not a claim that the entire dataset or the automatic inference router is error-free.

## Files

- `changes.json`: old/new CSV rows and reasons, including deleted color samples.
- `training_patch.json`: original/new encoded targets with source-image hashes, baseline manifest hash and heldout guard.
- `coverage.csv`: numeric coverage, visual-screen membership and correction membership per training photo.
- `screen_evidence.json`: ordered screen membership and hashes of the locally viewed contact sheets. Images remain in the local ignored cache.
- `crop_candidates.csv`: the original 257 outside-point flags, now with closed decisions and reasons.
- `crop_review.csv`: final visual decisions for all 258 screen records, distinguishing wrong-target crops, target undercoverage and the corrected-point case.
- `training_crop_revision.json`: guarded full-image training fallbacks for 257 photographs; no evaluation or inference overrides.
- `leg_retained_decisions.json`: decisions for the 15 enlarged leg candidates whose labels were retained.
- `color_retained_decisions.json`: enlarged color candidates retained because the points lie on the target's knit stripe, pale fabric, collar or waistband.
- `previous_fingerprints.json`: review fingerprints replaced by this scoped correction. Earlier review evidence and initial AI deliveries remain intact.
- `summary.json`, `verification.json`, `export_hashes.json`: counts, focused checks and reproducible derived-manifest hashes.

Current authoritative CSVs and owner copies contain the corrections. Their hashes and only the changed photo fingerprints were refreshed. Annotation origin and `needs_review` human-review status were preserved; the dataset retains its existing team AI review evidence.

## Separate experiment inputs

Keep the original Final B `final_manifest.json`, checkpoint and input/crop proof files unchanged. The baseline dataset commit remains `85317e74487cf5c55961223a07f2b39b1c80110d`; it identifies the parent, not the corrected labels. Generate a separate input using the small patch:

```bash
python data/inceleme/color_leg_20261213/apply_training_patch.py --manifest /path/to/original/final_manifest.json --output /path/to/color_manifest_20261213.json --features color
python data/inceleme/color_leg_20261213/apply_training_patch.py --manifest /path/to/original/final_manifest.json --output /path/to/leg_manifest_20261213.json --features leg_shape
```

For an eventual combined revision, use `--features color leg_shape` with another output path. The exporter checks the exact parent manifest, old targets, image identities, training membership/order and all heldout records. It refuses to overwrite a different output or the parent. `training_label_revision` records the patch hash and selected features.

Existing `improvement_experiments.py` intentionally rejects a changed manifest. These exports are data handoffs, not a bypass of that guard. A new experiment loader must first validate the original baseline through its existing guards, then explicitly apply the selected training-only revision. Record both baseline and derived signatures; in a separate proof copy refresh changed training target hashes while preserving source hashes, boxes and crop RGB hashes. Never rewrite the baseline run or its original proofs. Use a new tag/output directory.

Compare original-label versus corrected-label runs with identical architecture, initialization, crop pixels, seed and hyperparameters before attributing improvement to a new branch. Validation/test labels and inference remain unchanged. A later crop/routing experiment must use image-only automatic selection; do not use annotation points, garment labels or manual boxes to select validation/inference crops. The crop candidate list is diagnostic evidence, not an inference input.

## Reviewed training crop revision

The 257 repairs conservatively restore the complete source photograph. They do not invent bounding boxes or copy color points into a crop of the wrong garment. The fallback preserves all visible target detail at the cost of reintroducing background and other garments. It is a separate training-data repair, not an improvement demonstrated by validation results or a fix to the automatic inference router.

```bash
python data/inceleme/color_leg_20261213/apply_training_crop_revision.py --manifest /path/to/original/final_manifest.json --input-manifest /path/to/original/input_manifest.json --root /path/to/repo --output /path/to/reviewed_crop_input_manifest.json
```

The exporter verifies the exact baseline manifest/proofs, training membership, old boxes, source-image hashes and full RGB pixel hashes using the training pipeline's `RGB:width:height:` hash prefix. It writes a separate proof file. Unchanged training entries and all heldout proof entries remain identical. The source images themselves already exist; no alternate image download or annotation-point crop is needed.

The experiment loader must explicitly consume this revision in a new run: start from validated original inputs, apply the selected label patch, copy the original box cache, and replace only the listed training entries with the recorded full-image `fallback` boxes. Preserve validation entries and the original caches. In the derived proof copy, refresh target hashes for the chosen label patch; do not combine corrected targets with original target hashes. Use a separate crop cache, dataset signature, tag and output. These exports do not silently change the existing training CLI or checkpoints.

For both color and leg tasks, compare corrected labels with original crops against the same corrected labels with this training crop revision, holding architecture and training settings constant. Keep this comparison separate from new branch architectures and additional data. The old requirement to freeze every training crop applies to the label-only control; the crop-repair run explicitly changes only these 257 training inputs. Heldout inputs remain frozen in every run.
