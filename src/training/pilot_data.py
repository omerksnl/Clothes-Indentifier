"""Build masked product targets and reproducible, human-only evaluation splits."""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from src.annotation.schema import ROOT, VOCAB, read_csv
from src.dataset.combined import load_combined

MISSING = {'unknown', 'not_visible', 'not_applicable'}
FEATURES = [feature for feature in VOCAB if feature not in {'decoration', 'waist_closure', 'fit', 'image_view', 'presentation'}]
CLASSES = {feature: [value for value in VOCAB[feature] if value not in MISSING] for feature in FEATURES}
DECORATIONS = [value for value in VOCAB['decoration'] if value not in MISSING]


def target_for(rows, feature, strict):
    selected = [row for row in rows if row['feature'] == feature and row['status'] != 'rejected']
    if not selected or (strict and any(row['status'] != 'verified' for row in selected)):
        return None
    labels = {row['label'] for row in selected}
    if len(labels) != 1:
        return None  # Conflicting regional values cannot define a global target.
    label = next(iter(labels))
    if label in MISSING:
        return None
    if feature == 'decoration':
        values = json.loads(label) if label.startswith('[') else [label]
        if any(value not in DECORATIONS for value in values):
            return None
        return [float(value in values) for value in DECORATIONS]
    return CLASSES[feature].index(label) if label in CLASSES[feature] else None


def color_targets(rows, strict):
    selected = [row for row in rows if row['feature'] == 'color' and row['status'] != 'rejected']
    if strict and any(row['status'] != 'verified' for row in selected):
        return {}, False
    priorities = defaultdict(list)
    for row in selected:
        if row['label'] in MISSING:
            continue
        values = json.loads(row['label'])
        for value in values if isinstance(values, list) else [values]:
            priorities[value['priority']].append(value['rgb'])
    if sorted(priorities) != list(range(1, len(priorities) + 1)):
        return {}, False
    colors = {priority: [median(rgb[channel] for rgb in samples) / 255 for channel in range(3)]
              for priority, samples in priorities.items()}
    return colors, bool(colors)


def prepare_dataset(root=ROOT, seed=423, use_ai=True, ai_weight=0.35):
    root = Path(root)
    products, labels = load_combined(root)
    grouped = defaultdict(list)
    for row in labels:
        grouped[row['photo_id']].append(row)
    if len({product['photo_id'] for product in products}) != len(products):
        raise ValueError('Duplicate product photo IDs.')
    if set(grouped) != {product['photo_id'] for product in products}:
        raise ValueError('Combined product and label IDs do not match.')

    # Union both product IDs and exact image hashes before assigning a split.
    parent = {product['photo_id']: product['photo_id'] for product in products}

    def find(photo):
        while parent[photo] != photo:
            parent[photo] = parent[parent[photo]]
            photo = parent[photo]
        return photo

    keys = {}
    for product in products:
        photo = product['photo_id']
        image = root / product['image_path']
        image_hash = hashlib.sha256(image.read_bytes()).hexdigest()
        for key in (('product', product['source'], product['product_id']), ('image', image_hash)):
            if key in keys:
                parent[find(photo)] = find(keys[key])
            keys[key] = photo
    groups = defaultdict(list)
    for product in products:
        groups[find(product['photo_id'])].append(product)

    strata = defaultdict(list)
    for group, members in sorted(groups.items()):
        humans = [product for product in members if product['annotator'] == 'human']
        if humans:
            types = [target_for(grouped[p['photo_id']], 'garment_type', False) for p in humans]
            strata[str(Counter(types).most_common(1)[0][0])].append(group)
    rng = random.Random(seed)
    assignment = {group: 'train' for group in groups}
    for group_ids in strata.values():
        rng.shuffle(group_ids)
        count = len(group_ids)
        held = max(1, round(count * 0.15)) if count >= 3 else 0
        for group in group_ids[:held]:
            assignment[group] = 'test'
        for group in group_ids[held:2 * held]:
            assignment[group] = 'validation'

    records = []
    for product in products:
        photo = product['photo_id']
        rows = grouped[photo]
        split = assignment[find(photo)]
        is_ai = product['annotator'] == 'ai'
        if is_ai and (not use_ai or split != 'train'):
            continue
        if not any(row['status'] != 'rejected' for row in rows):
            continue
        targets, weights = {}, {}
        for feature in FEATURES + ['decoration']:
            target = target_for(rows, feature, strict=split != 'train')
            targets[feature] = target
            uncertain = any(row['feature'] == feature and row['status'] == 'needs_review' for row in rows)
            weights[feature] = ai_weight if is_ai else 0.5 if uncertain else 1.0
        colors, color_known = color_targets(rows, strict=split != 'train')
        records.append({
            'photo_id': photo, 'product_id': product['product_id'], 'image_path': product['image_path'],
            'target_bbox': json.loads(product.get('target_bbox', 'null')),
            'group': find(photo), 'split': split, 'annotator': product['annotator'],
            'targets': targets, 'weights': weights, 'colors': colors, 'color_known': color_known,
            'color_weight': ai_weight if is_ai else 0.5 if any(
                row['feature'] == 'color' and row['status'] == 'needs_review' for row in rows) else 1.0,
        })
    signature = hashlib.sha256()
    for name in ('products.csv', 'labels.csv', 'photos.csv', 'product_labels.csv', 'regions.csv'):
        path = root / 'data/combined' / name
        if path.exists():
            signature.update(path.read_bytes().replace(b'\r\n', b'\n'))
    return records, {'dataset_sha256': signature.hexdigest(), 'seed': seed,
                     'classes': CLASSES, 'decorations': DECORATIONS,
                     'split_counts': dict(Counter(record['split'] for record in records))}


def coverage(records):
    report = []
    for split in ('train', 'validation', 'test'):
        members = [record for record in records if record['split'] == split]
        for feature in FEATURES:
            counts = Counter(record['targets'][feature] for record in members if record['targets'][feature] is not None)
            for index, label in enumerate(CLASSES[feature]):
                report.append({'split': split, 'feature': feature, 'label': label, 'count': counts[index]})
    return report
