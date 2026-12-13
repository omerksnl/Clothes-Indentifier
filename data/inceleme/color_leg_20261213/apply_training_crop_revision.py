"""Export reviewed training crop proofs; preserve baseline and heldout inputs."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageOps


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def export(manifest_path, proof_path, root, output):
    revision_path = Path(__file__).with_name('training_crop_revision.json')
    revision = json.loads(revision_path.read_text(encoding='utf-8'))
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != revision['baseline_manifest_sha256']:
        raise ValueError('Use the unchanged baseline final manifest.')
    manifest = json.loads(raw)
    original = json.loads(proof_path.read_text(encoding='utf-8'))
    if digest(original) != revision['baseline_input_manifest_sha256']:
        raise ValueError('Baseline crop proof differs.')
    heldout = {s: manifest['records'][s] for s in ('validation', 'test')}
    if digest(heldout) != revision['heldout_records_sha256']:
        raise ValueError('Heldout references differ.')
    training = {r['photo_id']: r for r in manifest['records']['train']}
    if digest(list(training)) != revision['train_photo_ids_sha256']:
        raise ValueError('Training membership/order differs.')
    if [r['photo_id'] for r in original['train']] != list(training):
        raise ValueError('Training proof order differs.')
    result = copy.deepcopy(original)
    proofs = {r['photo_id']: r for r in result['train']}
    seen = set()
    for change in revision['overrides']:
        pid = change['photo_id']
        if pid in seen or pid not in training:
            raise ValueError('Duplicate or non-training override: ' + pid)
        seen.add(pid)
        record, proof = training[pid], proofs[pid]
        if (record['sha256'] != change['source_sha256'] or proof['source_sha256'] != record['sha256']
                or record['image_path'] != change['image_path'] or proof['box'] != change['old_box']
                or proof['targets_sha256'] != digest(record['targets'])):
            raise ValueError('Original image/crop/target differs: ' + pid)
        path = (root / record['image_path']).resolve()
        if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Source image changed/outside root: ' + pid)
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
        pixel_sha = hashlib.sha256(f'RGB:{image.width}:{image.height}:'.encode() + image.tobytes()).hexdigest()
        if (change['new_box'] != [0, 0, image.width, image.height]
                or change['new_size'] != list(image.size) or change['new_rgb_sha256'] != pixel_sha):
            raise ValueError('Full-image fallback pixels differ: ' + pid)
        proof.update(box=change['new_box'], status='fallback', size=list(image.size), rgb_sha256=pixel_sha)
    assert all(result[s] == original[s] for s in original if s != 'train')
    assert all(row == old for row, old in zip(result['train'], original['train']) if row['photo_id'] not in seen)
    encoded = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode()
    if output.resolve() in {manifest_path.resolve(), proof_path.resolve(), revision_path.resolve()}:
        raise ValueError('Choose a separate output; preserve original inputs.')
    if output.exists() and output.read_bytes() != encoded:
        raise ValueError('Output already differs; choose another path.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(encoded)
    print(json.dumps(dict(output=str(output), repaired_training_crops=len(seen),
                         proof_digest=digest(result), sha256=hashlib.sha256(encoded).hexdigest())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--input-manifest', required=True, type=Path)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    export(args.manifest, args.input_manifest, args.root, args.output)
