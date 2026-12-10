"""Current annotation targets and persistent product-group splits."""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from src.annotation.schema import ROOT, VOCAB, MULTI_FEATURES, read_csv
from src.annotation.review import write_csv, write_json

MISSING = {'unknown', 'not_visible', 'not_applicable'}
CATEGORIES = {k: [v for v in values if v not in MISSING] for k, values in VOCAB.items()
              if k not in MULTI_FEATURES | {'fit', 'image_view', 'presentation'}}
MULTILABEL = {k: [v for v in VOCAB[k] if v not in MISSING] for k in sorted(MULTI_FEATURES)}
FEATURES = list(CATEGORIES) + list(MULTILABEL)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def text_sha256(path):
    return hashlib.sha256(Path(path).read_text(encoding='utf-8-sig').encode('utf-8')).hexdigest()


def team_review_matches(folder):
    folder = Path(folder)
    path = folder / 'review_status.json'
    if not path.exists():
        return False
    evidence = json.loads(path.read_text(encoding='utf-8'))
    return evidence.get('review_type') == 'team_ai_cross_review' and all(
        evidence.get('files', {}).get(name) == text_sha256(folder / name)
        for name in ('selection.csv', 'labels.csv'))


def photo_team_reviewed(evidence, photo_id, image_sha256, targets):
    if evidence.get('review_type') != 'team_ai_cross_review':
        return False
    fingerprint = digest({'image_sha256': image_sha256, 'targets': targets})
    return evidence.get('photo_fingerprints', {}).get(photo_id) == fingerprint


def encode_targets(rows):
    active = defaultdict(list)
    for row in rows:
        if row['status'] != 'rejected':
            active[row['feature']].append(row['label'])
    cats, multi, applicable, states = {}, {}, {}, {}
    for feature in FEATURES:
        labels = set(active[feature])
        applicable[feature] = None
        states[feature] = 'missing'
        value = None
        if labels == {'not_applicable'}:
            applicable[feature], states[feature] = 0, 'not_applicable'
        elif labels and not labels & MISSING:
            if feature in CATEGORIES:
                if len(labels) == 1 and next(iter(labels)) in CATEGORIES[feature]:
                    value = CATEGORIES[feature].index(next(iter(labels)))
            else:
                union = set()
                for label in labels:
                    union.update(json.loads(label) if label.startswith('[') else [label])
                exclusive = {'none'} if feature == 'decoration' else {'pull_on', 'other'}
                if union and union <= set(MULTILABEL[feature]) and not (len(union) > 1 and union & exclusive):
                    value = [int(v in union) for v in MULTILABEL[feature]]
            if value is not None:
                applicable[feature], states[feature] = 1, 'known'
        elif len(labels) == 1:
            states[feature] = next(iter(labels))
        (cats if feature in CATEGORIES else multi)[feature] = value
    colors = {}
    valid = bool(active['color'])
    for label in active['color']:
        try:
            v = json.loads(label)
            rank, rgb = v['priority'], v['rgb']
            if rank not in (1, 2, 3) or len(rgb) != 3 or any(not 0 <= x <= 255 for x in rgb):
                valid = False
                continue
            if rank in colors and colors[rank] != rgb:
                valid = False
            colors[rank] = rgb
        except (ValueError, TypeError, KeyError):
            valid = False
    valid = valid and bool(colors) and sorted(colors) == list(range(1, len(colors) + 1))
    return {'categorical': cats, 'multilabel': multi, 'applicability': applicable, 'states': states,
            'rgb': [[x / 255 for x in colors.get(i, [0, 0, 0])] for i in range(1, 4)],
            'present': [int(i in colors) for i in range(1, 4)], 'color_known': bool(valid)}


def load_records(root=ROOT):
    root = Path(root)
    folder = root / 'data/etiketli'
    selected, labels = read_csv(folder / 'selection.csv'), read_csv(folder / 'labels.csv')
    team_reviewed = team_review_matches(folder)
    review_file = folder / 'review_status.json'
    review_evidence = json.loads(review_file.read_text(encoding='utf-8')) if review_file.exists() else {}
    index = {r['photo_id']: r for r in read_csv(folder / 'dataset_index.csv')}
    grouped = defaultdict(list)
    for row in labels:
        grouped[row['photo_id']].append(row)
    if len({r['photo_id'] for r in selected}) != len(selected):
        raise ValueError('Duplicate selection photo IDs.')
    if set(index) != {r['photo_id'] for r in selected} or set(grouped) - set(index):
        raise ValueError('Selection/index/label IDs disagree.')
    records = []
    for row in selected:
        photo = row['photo_id']
        if index[photo]['status'] == 'excluded':
            if grouped[photo]:
                raise ValueError(f'Excluded image has labels: {photo}')
            continue
        rows = grouped[photo]
        if not rows:
            continue
        targets = encode_targets(rows)
        typ = targets['categorical']['garment_type']
        image = (root / row['image_path']).resolve()
        if not image.is_relative_to(root.resolve()) or not image.is_file():
            raise ValueError(f'Invalid image path: {photo}')
        actual_hash = hashlib.sha256(image.read_bytes()).hexdigest()
        if actual_hash != row['sha256']:
            raise ValueError(f'Image changed: {photo}')
        presentation = next((r['label'] for r in rows if r['feature'] == 'presentation'), 'unknown')
        visual_rows = [r for r in rows if r['feature'] in FEATURES + ['color']]
        records.append({**{k: row[k] for k in ('photo_id', 'product_id', 'image_path', 'sha256', 'source', 'labeler')},
                        'targets': targets, 'verified': bool(visual_rows) and all(r['status'] == 'verified' for r in visual_rows),
                        'team_reviewed': team_reviewed or photo_team_reviewed(review_evidence, photo, actual_hash, targets),
                        'presentation': presentation, 'type_known': typ is not None,
                        'stratum': [CATEGORIES['garment_type'][typ] if typ is not None else row['garment_type'],
                                    row['source'], row['gender'], row['labeler'], presentation]})
    return records


def group_records(records, root=ROOT, perceptual=True):
    import numpy as np
    from PIL import Image, ImageOps
    parent = {r['photo_id']: r['photo_id'] for r in records}
    identity_parent = dict(parent)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(b)] = find(a)

    def identity_find(x):
        while identity_parent[x] != x:
            identity_parent[x] = identity_parent[identity_parent[x]]
            x = identity_parent[x]
        return x

    keys, buckets = {}, defaultdict(list)
    thumbnails = {}
    alias_file = Path(root) / 'data/etiketli/group_overrides.csv'
    aliases = {}
    for row in read_csv(alias_file) if alias_file.exists() else []:
        if not row['group_id'] or row['photo_id'] in aliases:
            raise ValueError('Empty or duplicate group override.')
        aliases[row['photo_id']] = row['group_id']
    x = np.arange(32)
    dct = np.cos(np.pi * (2 * x[None, :] + 1) * x[:, None] / 64)
    for r in sorted(records, key=lambda r: r['photo_id']):
        photo = r['photo_id']
        family = r['product_id'].lower().split('_')[:2]
        identifiers = [('family', r['source'], '_'.join(family)), ('sha256', r['sha256'])]
        if photo in aliases:
            identifiers.append(('alias', aliases[photo]))
        for key in identifiers:
            if key in keys:
                union(photo, keys[key])
                identity_parent[identity_find(keys[key])] = identity_find(photo)
            keys[key] = photo
        if perceptual:
            with Image.open(Path(root) / r['image_path']) as im:
                image = ImageOps.exif_transpose(im)
                pixels = np.asarray(image.convert('L').resize((32, 32)), dtype=float)
                thumbnails[photo] = np.asarray(image.convert('RGB').resize((64, 64)), dtype=np.uint8)
            low = (dct @ pixels @ dct.T)[:8, :8].flatten()
            bits = low > np.median(low[1:])
            h = sum(int(b) << i for i, b in enumerate(bits))
            candidates = set()
            for part in range(3):
                candidates.update(buckets[(part, (h >> (part * 22)) & ((1 << 22) - 1))])
            for old_photo, old_h in candidates:
                if (h ^ old_h).bit_count() <= 2:
                    error = np.abs(thumbnails[photo].astype(np.int16) - thumbnails[old_photo].astype(np.int16))
                    # pHash proposes candidates; matching silhouettes alone are not duplicates.
                    if error.mean() <= 3 and (error.max(axis=2) > 12).mean() <= .01:
                        union(photo, old_photo)
            for part in range(3):
                buckets[(part, (h >> (part * 22)) & ((1 << 22) - 1))].append((photo, h))
    members = defaultdict(list)
    for r in records:
        members[find(r['photo_id'])].append(r['photo_id'])
    stable = {key: min(values) for key, values in members.items()}
    identities = defaultdict(list)
    for r in records:
        identities[identity_find(r['photo_id'])].append(r['photo_id'])
    stable_identity = {key: min(values) for key, values in identities.items()}
    return [{**r, 'group': stable[find(r['photo_id'])],
             'identity_group': stable_identity[identity_find(r['photo_id'])]} for r in records]


def balanced_order(records, seed):
    rng = random.Random(seed)
    classes = defaultdict(lambda: defaultdict(list))
    for r in sorted(records, key=lambda r: r['photo_id']):
        classes[r['stratum'][0]][tuple(r['stratum'][1:])].append(r['photo_id'])
    for buckets in classes.values():
        for values in buckets.values():
            rng.shuffle(values)
    totals = {k: {s: len(v) for s, v in b.items()} for k, b in classes.items()}
    taken = {k: Counter() for k in classes}
    order = []
    while any(any(b.values()) for b in classes.values()):
        for k in sorted(classes):
            buckets = classes[k]
            remaining = [s for s in buckets if buckets[s]]
            if not remaining:
                continue
            n = sum(taken[k].values()) + 1
            size = sum(totals[k].values())
            s = max(sorted(remaining), key=lambda s: n * totals[k][s] / size - taken[k][s])
            order.append(buckets[s].pop())
            taken[k][s] += 1
    return order


def make_split(records, previous=None, validation_size=300, test_size=300, seed=423):
    current = {r['photo_id']: r for r in records}
    by_group = defaultdict(list)
    by_identity = defaultdict(list)
    for r in records:
        by_group[r['group']].append(r['photo_id'])
        by_identity[r.get('identity_group', r['photo_id'])].append(r['photo_id'])
    assignments = {} if previous is None else dict(previous['assignments'])
    old_order = [] if previous is None else list(previous['train_order'])
    if previous:
        if seed != previous['seed']:
            raise ValueError('Split seed changed.')
        for photo in assignments:
            if photo not in current or current[photo]['sha256'] != previous['images'][photo]:
                raise ValueError(f'Existing split image removed or changed: {photo}')
        for members in by_group.values():
            existing = [p for p in members if p in assignments]
            if len(existing) > 1 and any(assignments[p] != 'pool' for p in existing):
                raise ValueError(f'Previously separate products now share a group: {existing[:5]}')
        for members in by_identity.values():
            if sum(p in assignments for p in members) > 1:
                raise ValueError('Previously separate products now share an identity; resolve the old split explicitly.')
    representatives = []
    duplicates = []
    for members in by_identity.values():
        chosen = next((p for p in members if p in assignments), min(members))
        representatives.append(current[chosen])
        duplicates.extend(p for p in members if p != chosen)
    new = [r for r in representatives if r['photo_id'] not in assignments]
    related = []
    for r in new:
        if any(assignments.get(p) in ('validation', 'test') for p in by_group[r['group']]):
            related.append(r['photo_id'])
    new = [r for r in new if r['photo_id'] not in related]
    order = balanced_order(new, seed)
    if previous is None:
        held = validation_size + test_size
        if min(validation_size, test_size) <= 0 or len(order) <= held:
            raise ValueError('Not enough independent products for holdouts.')
        types = sorted({r['stratum'][0] for r in representatives if r.get('type_known', True)})
        eligible = defaultdict(list)
        for p in order:
            if current[p].get('type_known', True) and len(by_group[current[p]['group']]) == 1:
                eligible[current[p]['stratum'][0]].append(p)
        for i, typ in enumerate(types):
            nv = validation_size // len(types) + int(i < validation_size % len(types))
            nt = test_size // len(types) + int(i < test_size % len(types))
            if len(eligible[typ]) < nv + nt:
                raise ValueError(f'Not enough known {typ} products for balanced evaluation.')
            assignments.update({p: 'validation' for p in eligible[typ][:nv]})
            assignments.update({p: 'test' for p in eligible[typ][nv:nv + nt]})
        order = [p for p in order if p not in assignments]
    assignments.update({p: 'pool' for p in order})
    return {'version': 1, 'seed': seed, 'assignments': assignments,
            'train_order': old_order + order, 'duplicates': sorted(duplicates), 'reserved_related': sorted(related),
            'images': {p: current[p]['sha256'] for p in assignments}}


def prepare(output, root=ROOT):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'splits.json'
    previous = json.loads(path.read_text()) if path.exists() else None
    records = group_records(load_records(root), root)
    split = make_split(records, previous)
    split['perceptual_grouping'] = 'phash64_hamming2_rgb64_mae3_fraction_gt12_le0.01_v2'
    split['inventory_sha256'] = inventory_signature(records, root)
    write_json(path, split)
    write_csv(output / 'splits.csv', ['photo_id', 'split', 'train_rank', 'group'],
              [{'photo_id': p, 'split': s, 'train_rank': split['train_order'].index(p) + 1 if s == 'pool' else '',
                'group': next(r['group'] for r in records if r['photo_id'] == p)} for p, s in split['assignments'].items()])
    write_csv(output / 'evaluation_photos.csv', ['photo_id', 'split', 'garment_type', 'image_path', 'review_status'],
              [{'photo_id': r['photo_id'], 'split': split['assignments'][r['photo_id']],
                'garment_type': r['stratum'][0], 'image_path': r['image_path'], 'review_status': review_status([r])}
               for r in records if split['assignments'].get(r['photo_id']) in ('validation', 'test')])
    print(f"Fixed validation/test: 300/300; training pool: {len(split['train_order'])}; identity duplicates: {len(split['duplicates'])}; related to heldout: {len(split['reserved_related'])}")
    return split


def inventory_signature(records, root):
    aliases = Path(root) / 'data/etiketli/group_overrides.csv'
    return digest({'products': sorted((r['photo_id'], r['sha256'], r['source'], r['product_id']) for r in records),
                   'aliases': aliases.read_text(encoding='utf-8') if aliases.exists() else ''})


def review_status(records):
    if all(r['verified'] for r in records):
        return 'human_verified'
    if all(r['verified'] or r.get('team_reviewed', False) for r in records):
        return 'team_ai_reviewed'
    return 'unreviewed_provisional'


def subsets(output, train_size, root=ROOT, allow_unverified=False, max_shortfall=5):
    split = json.loads((Path(output) / 'splits.json').read_text())
    records = {r['photo_id']: r for r in load_records(root)}
    if inventory_signature(list(records.values()), root) != split.get('inventory_sha256'):
        raise ValueError('Product inventory/group overrides changed; run prepare to check duplicate groups first.')
    for p, sha in split['images'].items():
        if p not in records or records[p]['sha256'] != sha:
            raise ValueError(f'Split image missing/changed; resolve before training: {p}')
    if train_size == 'all':
        train_size = len(split['train_order'])
    if train_size <= 0 or len(split['train_order']) < train_size - max_shortfall:
        raise ValueError(f"Requested {train_size} products, available pool {len(split['train_order'])}.")
    result = {'train': [records[p] for p in split['train_order'][:train_size]]}
    for s in ('validation', 'test'):
        result[s] = [records[p] for p, assigned in split['assignments'].items() if assigned == s]
        if len(result[s]) == 300:
            counts = Counter(r['targets']['categorical']['garment_type'] for r in result[s])
            if counts != Counter({i: 50 for i in range(len(CATEGORIES['garment_type']))}):
                raise ValueError(f'{s}: corrected garment types changed the 50/class quota. Review the evaluation protocol explicitly.')
        unreviewed = sum(not (r['verified'] or r.get('team_reviewed', False)) for r in result[s])
        if not allow_unverified and unreviewed:
            raise ValueError(f'{s}: {unreviewed} photos have no matching team review. '
                             'Confirm the completed review for the current dataset in review_status.json; '
                             'unreviewed experiments require --allow-unreviewed-eval.')
    return result


def distribution(records):
    output = []
    for split, members in records.items():
        for feature, values in CATEGORIES.items():
            counts = Counter(r['targets']['categorical'][feature] for r in members)
            output.extend({'split': split, 'feature': feature, 'label': label, 'count': counts[i]} for i, label in enumerate(values))
        for feature, values in MULTILABEL.items():
            for i, label in enumerate(values):
                count = sum(r['targets']['multilabel'][feature][i] for r in members if r['targets']['multilabel'][feature] is not None)
                output.append({'split': split, 'feature': feature, 'label': label, 'count': count})
        for feature in FEATURES:
            counts = Counter(r['targets']['states'][feature] for r in members)
            output.extend({'split': split, 'feature': feature + '_state', 'label': label, 'count': n} for label, n in sorted(counts.items()))
        for field in ('source', 'labeler', 'presentation'):
            counts = Counter(r[field] for r in members)
            output.extend({'split': split, 'feature': field, 'label': label, 'count': n} for label, n in sorted(counts.items()))
    return output
