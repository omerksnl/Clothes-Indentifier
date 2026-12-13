"""Export a separate training-label revision without changing the baseline."""
import argparse
import copy
import hashlib
import json
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def apply(manifest_path, output, features):
    patch_path = Path(__file__).with_name('training_patch.json')
    patch = json.loads(patch_path.read_text(encoding='utf-8'))
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != patch['baseline_manifest_sha256']:
        raise ValueError('Use the unchanged baseline final_manifest.json.')
    if output.resolve() == manifest_path.resolve():
        raise ValueError('Choose a separate output; preserve the baseline.')
    manifest = json.loads(raw)
    heldout = {s: manifest['records'][s] for s in ('validation', 'test')}
    if digest(heldout) != patch['heldout_records_sha256']:
        raise ValueError('Validation/test records differ.')
    training = {r['photo_id']: r for r in manifest['records']['train']}
    if digest(list(training)) != patch['train_photo_ids_sha256']:
        raise ValueError('Training membership/order differs.')
    count = 0
    for change in patch['changes']:
        record = training[change['photo_id']]
        if record['sha256'] != change['image_sha256'] or record['targets'] != change['old_targets']:
            raise ValueError('Original image or target differs: ' + change['photo_id'])
        selected = set(change['features']) & set(features)
        if not selected:
            continue
        target = copy.deepcopy(record['targets'])
        if 'color' in selected:
            for key in ('rgb', 'present', 'color_known'):
                target[key] = change['new_targets'][key]
        if 'leg_shape' in selected:
            for key in ('categorical', 'applicability', 'states'):
                target[key]['leg_shape'] = change['new_targets'][key]['leg_shape']
        record['targets'] = target
        count += 1
    assert digest(heldout) == patch['heldout_records_sha256']
    manifest['training_label_revision'] = dict(
        name='color_leg_20261213', features=sorted(features), corrected_photos=count,
        baseline_manifest_sha256=patch['baseline_manifest_sha256'],
        patch_sha256=hashlib.sha256(patch_path.read_bytes()).hexdigest(),
        heldout_records_sha256=patch['heldout_records_sha256'])
    encoded = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    if output.exists() and output.read_bytes() != encoded:
        raise ValueError('Output already differs; choose a new output path.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(encoded)
    print(json.dumps(dict(output=str(output), corrected_photos=count,
                         sha256=hashlib.sha256(encoded).hexdigest())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--features', required=True, nargs='+', choices=['color', 'leg_shape'])
    args = parser.parse_args()
    apply(args.manifest, args.output, args.features)
