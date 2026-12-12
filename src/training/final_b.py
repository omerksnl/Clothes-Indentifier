"""Final reviewed-data B run, isolated from historical experiment signatures."""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import importlib.metadata
import json
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageOps

from . import pipeline, pipeline_v2, pipeline_resume, training_v3
from .experiment import dataset_signature, prepare_run_config, code_signature, compatible_code_signature
from .experiment_data import CATEGORIES, MULTILABEL, digest, distribution
from src.annotation.review import write_csv


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def build_manifest(args):
    from collections import defaultdict
    from .experiment_data import load_records, group_records, encode_targets, FEATURES, team_review_matches, photo_team_reviewed
    from src.annotation.schema import read_csv
    if not all((args.training_csv, args.manifest_pin, args.frozen_root)):
        raise ValueError('build-manifest needs training-csv, manifest-pin and frozen-root.')
    pin = read(args.manifest_pin)
    canonical = args.training_csv.read_text(encoding='utf-8-sig').encode('utf-8')
    if hashlib.sha256(canonical).hexdigest() != pin['training_manifest_sha256']:
        raise ValueError('Bora training CSV hash differs from its LF-canonical pin.')
    with args.training_csv.open(encoding='utf-8-sig', newline='') as stream:
        ids = [row['photo_id'] for row in csv.DictReader(stream)]
    if len(ids) != len(set(ids)) or len(ids) != pin['final_valid_training']:
        raise ValueError('Bora CSV training membership/count is invalid.')
    print('Loading reviewed labels and checking product/perceptual groups on Colab.', flush=True)
    current = {r['photo_id']: r for r in group_records(load_records(args.root), args.root)}
    folder = args.frozen_root/'data/etiketli'
    selected = {r['photo_id']: r for r in read_csv(folder/'selection.csv')}
    labels = defaultdict(list)
    for row in read_csv(folder/'labels.csv'):
        labels[row['photo_id']].append(row)
    evidence = read(folder/'review_status.json')
    globally_reviewed = team_review_matches(folder)
    source_ids = read(args.source_run/'photo_ids.json')
    records = {'train': [current[p] for p in ids]}
    for split in ('validation', 'test'):
        records[split] = []
        for photo in source_ids[split]:
            if photo not in current or photo not in selected or current[photo]['sha256'] != selected[photo]['sha256']:
                raise ValueError('Frozen held-out image missing/changed: ' + photo)
            rows, selection = labels[photo], selected[photo]
            targets = encode_targets(rows)
            visual = [r for r in rows if r['feature'] in FEATURES+['color']]
            presentation = next((r['label'] for r in rows if r['feature']=='presentation'), 'unknown')
            typ = targets['categorical']['garment_type']
            metadata = {k:selection[k] for k in ('product_id','image_path','sha256','source','labeler')}
            records[split].append(dict(current[photo], **metadata, targets=targets,
                verified=bool(visual) and all(r['status']=='verified' for r in visual),
                team_reviewed=globally_reviewed or photo_team_reviewed(evidence,photo,selection['sha256'],targets),
                presentation=presentation,
                stratum=[CATEGORIES['garment_type'][typ] if typ is not None else selection['garment_type'],
                         selection['source'],selection['gender'],selection['labeler'],presentation]))
    all_ids = [r['photo_id'] for members in records.values() for r in members]
    if len(all_ids) != len(set(all_ids)) or set(all_ids) != set(current):
        raise ValueError('Training CSV and original held-out IDs must partition the accepted data.')
    missing = [r['photo_id'] for members in records.values() for r in members
               if not (r['verified'] is True or r['team_reviewed'] is True)]
    if missing:
        raise ValueError(f'{len(missing)} records lack matching completed review, including {missing[:5]}. '
                         'Schema/duplicate checks alone are not annotation cross-review; ask Bora to finish evidence.')
    manifest = dict(schema_version=1, dataset_commit=pin['data_commit'], review_complete=True,
                    grouping_complete=True, records=records)
    if args.manifest.exists() and read(args.manifest) != manifest:
        raise ValueError('Existing final manifest differs; preserve it and select a new output.')
    pipeline.atomic_json(args.manifest, manifest)
    checked_inputs(args)
    print('Final encoded manifest exported with frozen references and actual review flags.', flush=True)


def checked_inputs(args):
    manifest = read(args.manifest)
    if (manifest.get('schema_version') != 1 or manifest.get('review_complete') is not True
            or manifest.get('grouping_complete') is not True):
        raise ValueError('Bora must deliver a reviewed, grouped schema_version=1 manifest.')
    if not re.fullmatch('[a-f0-9]{40}', manifest.get('dataset_commit', '')):
        raise ValueError('Manifest needs the full immutable dataset commit.')
    records = copy.deepcopy(manifest['records'])
    if set(records) != {'train', 'validation', 'test'} or not records['train']:
        raise ValueError('Manifest needs train/validation/test records.')
    parent = read(args.boxes_from)
    parent_inputs = read(args.parent_input_manifest)
    if digest(parent_inputs) != 'df584ed3de747ab2f1cdc9fe090da8899ae6e735f68d02152b7d50e68c6004a9':
        raise ValueError('Use the original seed423 B input manifest from its verified handoff.')
    protocol = parent['protocol']
    source = read(args.source_run / 'run.json')
    if source.get('seed') != 423 or 'pipeline' in source:
        raise ValueError('Source must be the original full-image seed423 router.')
    source_sha = pipeline.file_sha(args.source_run / 'best.pt')
    if (protocol.get('checkpoint_sha256') != source_sha
            or source_sha != 'f33b6791d303baa1283670fa2d7273c4cc8d57bd7e24b9742c0b05d998fd412d'):
        raise ValueError('Parent boxes and source router checkpoint disagree.')
    if not (protocol.get('version') == 2 or
            (protocol.get('version') == 3 and protocol.get('v3_policy') == 'v2')):
        raise ValueError('Use completed automatic V2/B-v2 boxes, not C/D or manual boxes.')
    if (protocol.get('detector_revision') != pipeline.DETECTOR_REVISION
            or protocol['parameters'].get('padding') != pipeline_v2.PADDING
            or protocol['parameters'].get('margin') != .15):
        raise ValueError('Parent crop protocol does not match the selected B routing.')
    if source['classes'] != CATEGORIES or source['multilabel'] != MULTILABEL:
        raise ValueError('Source vocabulary changed.')
    if (protocol.get('source_config_sha256') != digest(source)
            or not compatible_code_signature(source['code_sha256'], code_signature())):
        raise ValueError('Original source model metadata/training implementation changed.')
    heldout = {s: [{k: r[k] for k in ('photo_id', 'sha256', 'targets')} for r in records[s]]
               for s in ('validation', 'test')}
    if (protocol['heldout_sha256'] != '6a140e2f4fbcb98718d437b96082e6867c7868976fcced89da617da034080ec6'
            or digest(heldout) != protocol['heldout_sha256']):
        raise ValueError('Frozen held-out IDs/order/images/targets changed; do not bypass this check.')
    ids, hashes, groups = set(), set(), {}
    root = args.root.resolve()
    for split, members in records.items():
        if split != 'train' and len(members) != 300:
            raise ValueError('Original 300/300 held-out records are required.')
        for record in members:
            required = {'photo_id', 'image_path', 'sha256', 'targets', 'group', 'source',
                        'presentation', 'labeler', 'stratum', 'verified', 'team_reviewed'}
            if not required.issubset(record):
                raise ValueError('Incomplete data record; missing: ' + ', '.join(sorted(required-set(record))))
            photo = record['photo_id']
            if photo in ids or record['sha256'] in hashes:
                raise ValueError('Duplicate photo/image across the manifest: ' + photo)
            ids.add(photo); hashes.add(record['sha256'])
            group = record.get('group')
            if not group or (group in groups and groups[group] != split):
                raise ValueError('Missing group or train/held-out group leakage: ' + photo)
            groups[group] = split
            if not (record.get('verified') is True or record.get('team_reviewed') is True):
                raise ValueError('Missing actual matching review: ' + photo)
            path = (root / record['image_path']).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                raise ValueError('Image must exist inside the pinned data checkout: ' + photo)
            if pipeline.file_sha(path) != record['sha256']:
                raise ValueError('Changed image: ' + photo)
            record['image_path'] = str(path)
    packages = {p: importlib.metadata.version(p) for p in
                ('torch', 'torchvision', 'numpy', 'Pillow', 'transformers', 'scikit-learn')}
    signature = digest({name: Path(__file__).with_name(name).read_text(encoding='utf-8') for name in
                        ('final_b.py', 'training_v3.py', 'pipeline_v2.py', 'pipeline_resume.py',
                         'pipeline.py', 'experiment_models.py', 'experiment_data.py', 'experiment_metrics.py')})
    final_protocol = dict(protocol, version=3, v3_policy='v2',
                          final_wrapper_sha256=signature, packages=packages,
                          parent_boxes_sha256=pipeline.file_sha(args.boxes_from),
                          parent_input_manifest_sha256=pipeline.file_sha(args.parent_input_manifest),
                          final_manifest_sha256=pipeline.file_sha(args.manifest))
    return records, source, parent, final_protocol


def cache_for(args, records, parent, protocol):
    path = args.output / 'boxes.json'
    if path.resolve() == args.boxes_from.resolve():
        raise ValueError('Output must not overwrite the parent boxes.')
    required = {r['photo_id']: r for s in ('train', 'validation') for r in records[s]}
    if path.exists():
        cache = read(path)
        if cache['protocol'] != protocol:
            raise ValueError('Final cache inputs/environment changed; select a new output/TAG.')
    else:
        cache = dict(protocol=protocol, entries={}, coarse={}, sessions=[])
        for photo, record in required.items():
            entry = parent['entries'].get(photo)
            if entry:
                if entry['image_sha256'] != record['sha256']:
                    raise ValueError('An existing frozen crop image changed: ' + photo)
                cache['entries'][photo] = copy.deepcopy(entry)
                if photo in parent.get('coarse', {}):
                    cache['coarse'][photo] = copy.deepcopy(parent['coarse'][photo])
        if any(r['photo_id'] not in cache['entries'] for r in records['validation']):
            raise ValueError('Parent must contain every frozen validation crop; they cannot be regenerated.')
        pipeline.atomic_json(path, cache)
    for photo, entry in cache['entries'].items():
        if photo not in required or entry['image_sha256'] != required[photo]['sha256']:
            raise ValueError('Final cache has stale/foreign entries: ' + photo)
    return cache


def prepare(args, records, cache):
    import torch
    selected = [r for s in ('train', 'validation') for r in records[s]]
    missing = [r for r in selected if r['photo_id'] not in cache['entries']]
    print(f'Reusing {len(selected)-len(missing)} boxes; preparing only {len(missing)} missing photos.', flush=True)
    if not missing:
        return
    if not torch.cuda.is_available():
        raise ValueError('Select a Colab GPU; detector preparation is not run on CPU.')
    started = time.perf_counter()
    session = dict(status='running', selected=len(missing), new_boxes=0, seconds=0.)
    for old in cache['sessions']:
        if old['status'] == 'running':
            old['status'] = 'interrupted'
    cache['sessions'].append(session)
    path = args.output / 'boxes.json'
    detector = None
    try:
        pipeline.source_probabilities(missing, args.source_run/'best.pt', cache, path, 4, started)
        detector = pipeline_v2.VerifiedDetector(args.source_run/'best.pt', padding=.15)
        for index, record in enumerate(missing, 1):
            coarse = cache['coarse'][record['photo_id']]
            if coarse['image_sha256'] != record['sha256']:
                raise ValueError('Stale router prediction.')
            with Image.open(record['image_path']) as original:
                image = ImageOps.exif_transpose(original).convert('RGB')
                candidates = detector(image, coarse['probabilities'])
                entry = pipeline_v2.select_box(candidates, coarse['probabilities'], image.size)
            cache['entries'][record['photo_id']] = dict(entry, image_sha256=record['sha256'])
            session['new_boxes'] += 1
            if index % 25 == 0:
                pipeline.checkpoint_preparation(path, cache, started)
                print(f'New boxes {index}/{len(missing)}', flush=True)
        session['status'] = 'complete'
    finally:
        if session['status'] == 'running':
            session['status'] = 'interrupted'
        pipeline.checkpoint_preparation(path, cache, started)
        del detector
        torch.cuda.empty_cache()


def materialize(args, records, cache):
    result, manifest = {}, {}
    proofs = {r['photo_id']: r for rows in read(args.parent_input_manifest).values() for r in rows}
    for split in ('train', 'validation'):
        result[split], manifest[split] = [], []
        for index, record in enumerate(records[split], 1):
            entry = cache['entries'].get(record['photo_id'])
            if entry is None:
                raise ValueError('Run prepare first; missing crop: ' + record['photo_id'])
            crop, evidence = pipeline_resume.stable_input(record, entry, args.crop_cache)
            if record['photo_id'] in proofs:
                verify_pixels(evidence, proofs[record['photo_id']], split)
            result[split].append(crop); manifest[split].append(evidence)
            if index % 1000 == 0:
                print(f'{split}: materialized {index}/{len(records[split])}', flush=True)
    result['test'] = []
    return result, manifest


def verify_pixels(current, frozen, split):
    fields = ['source_sha256', 'box', 'status', 'size', 'rgb_sha256']
    if split == 'validation':
        fields.append('targets_sha256')
    if any(current[k] != frozen[k] for k in fields):
        raise ValueError('Frozen crop pixels/reference changed: ' + current['photo_id']
                         + '. Use the original image/box and Pillow environment; do not rewrite proofs.')


def train(args, records, source, cache):
    import torch
    from .experiment_models import gpu_profile, prepare_hardware
    if not torch.cuda.is_available():
        raise ValueError('Final training requires a Colab GPU.')
    run = args.output / f'finetune_seed423_{args.tag}'
    run.mkdir(parents=True, exist_ok=True)
    profile = gpu_profile(args.micro_batch)
    if (run/'training_summary.json').exists():
        config = read(run/'run.json')
        if config['pipeline'] != cache['protocol'] or config['micro_batch'] != args.micro_batch:
            raise ValueError('Completed final run differs; use a new output/TAG.')
        print('Completed final B already exists; no training repeated.', flush=True)
        return
    if (run/'last.pt').exists():
        prepare_hardware(run, profile)
    cropped, manifest = materialize(args, records, cache)
    config = dict(source, method='finetune', seed=423, training_seed=423, source_seed=423,
                  image_size=384, epochs=25, patience=5, micro_batch=args.micro_batch,
                  effective_batch=32, head_lr=.001, encoder_lr=.00003, weight_decay=.0001,
                  pipeline=cache['protocol'], dataset_sha256=dataset_signature(cropped),
                  input_manifest_sha256=digest(manifest), packages=cache['protocol']['packages'],
                  training_objective='effective-batch-masked-means-v1',
                  train_count=len(records['train']),
                  training_v3_sha256=cache['protocol']['final_wrapper_sha256'], python=sys.version)
    prepare_run_config(run, config)
    pipeline.atomic_json(run/'input_manifest.json', manifest)
    pipeline.atomic_json(run/'photo_ids.json', {s: [r['photo_id'] for r in members] for s, members in records.items()})
    rows = distribution(records)
    write_csv(run/'distribution.csv', list(rows[0]), rows)
    training_v3.train_neural(cropped, args.root, args.output, run, config)


def evaluate(args, records, cache):
    import torch
    from .experiment_models import AttributeModel, predict_neural, gpu_profile
    from .experiment_metrics import score
    from .error_report import generate_report
    run = args.output / f'finetune_seed423_{args.tag}'
    if not (run/'training_summary.json').is_file():
        raise ValueError('Complete this final run before validation.')
    config = read(run/'run.json')
    if config['pipeline'] != cache['protocol']:
        raise ValueError('Run and data/crop protocol disagree.')
    if config['micro_batch'] != args.micro_batch:
        raise ValueError('Use the run micro-batch for reproducible validation.')
    cropped, manifest = materialize(args, records, cache)
    if digest(manifest) != config['input_manifest_sha256']:
        raise ValueError('Model inputs/targets changed after training.')
    state = torch.load(run/'best.pt', map_location='cpu', weights_only=True)
    device = torch.device(gpu_profile()['device'])
    model = AttributeModel(pretrained=False).to(device).eval()
    model.load_state_dict(state['model'], strict=True)
    predictions = predict_neural(model, cropped['validation'], args.root, device, args.micro_batch)
    metrics = score(records['validation'], predictions)
    pipeline.atomic_json(run/'validation_metrics.json', metrics)
    by_id = {r['photo_id']: p for r, p in zip(records['validation'], predictions)}
    pipeline.atomic_json(run/'validation_predictions.json', [dict(photo_id=p, prediction=v) for p, v in by_id.items()])
    pipeline.atomic_json(run/'validation_protocol.json', dict(
        heldout_sha256=cache['protocol']['heldout_sha256'], threshold=.5,
        checkpoint_sha256=pipeline.file_sha(run/'best.pt'), best_epoch=state['epoch']+1,
        input_manifest_sha256=config['input_manifest_sha256'], test_evaluated=False, paid_api_calls=0))
    generate_report(records['validation'], {'final_B': by_id}, run/'validation_analysis',
                    root=args.root, boxes=cache, histories={'final_B': read(run/'history.json')}, max_gallery=24)
    print(json.dumps(dict(validation_macro_f1=metrics['selection_macro_f1'],
                          type_accuracy=metrics['garment_type']['accuracy'],
                          rgb_mae=metrics['color']['mae_rgb_0_255']), indent=2), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['build-manifest', 'preflight', 'prepare', 'train', 'validate'])
    for name in ('manifest', 'root', 'source-run', 'boxes-from', 'parent-input-manifest', 'output', 'crop-cache'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--tag', default='final_B_reviewed_v1')
    parser.add_argument('--training-csv', type=Path)
    parser.add_argument('--manifest-pin', type=Path)
    parser.add_argument('--frozen-root', type=Path)
    parser.add_argument('--micro-batch', type=int, choices=[1, 2, 4, 8, 16, 32], default=4)
    args = parser.parse_args(argv)
    if not re.fullmatch('[A-Za-z0-9_-]+', args.tag):
        raise ValueError('Use a simple, new final TAG.')
    if args.command == 'build-manifest':
        build_manifest(args)
        return
    records, source, parent, protocol = checked_inputs(args)
    print({s: len(rows) for s, rows in records.items()}, flush=True)
    if args.command == 'preflight':
        proofs = {r['photo_id']: r for r in read(args.parent_input_manifest)['validation']}
        for record in records['validation']:
            entry = parent['entries'].get(record['photo_id'])
            if entry is None or record['photo_id'] not in proofs:
                raise ValueError('Every frozen validation crop and proof is required.')
            _, evidence = pipeline_resume.stable_input(record, entry, args.crop_cache)
            verify_pixels(evidence, proofs[record['photo_id']], 'validation')
        print('Frozen held-out records and source protocol match. No ML workload started.', flush=True)
        return
    cache = cache_for(args, records, parent, protocol)
    if args.command == 'prepare':
        prepare(args, records, cache)
    elif args.command == 'train':
        train(args, records, source, cache)
    else:
        evaluate(args, records, cache)


if __name__ == '__main__':
    main()
