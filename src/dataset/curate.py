"""Rebuild the combined dataset with separate product, photo and region scopes."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from PIL import Image

from src.annotation.review import validate_coords, write_csv, write_json
from src.annotation.schema import ROOT, VOCAB, read_csv

PRODUCT_FEATURES = {'garment_type', 'fit', 'material_composition'}
PHOTO_FEATURES = {'image_view', 'presentation'}
VISUAL_FEATURES = [feature for feature in VOCAB if feature not in PRODUCT_FEATURES | PHOTO_FEATURES] + ['color']
UPPER_ONLY = {'neckline_shape', 'collar_shape', 'sleeve_length', 'hood'}
LOWER_ONLY = {'leg_shape', 'trouser_length', 'pleats', 'waist_closure'}
MISSING = {'unknown', 'not_visible', 'not_applicable'}
LABEL_FIELDS = ['photo_id', 'feature', 'label', 'status', 'annotator', 'model', 'reviewer']


def canonical(value):
    try:
        return json.dumps(json.loads(value), ensure_ascii=False, separators=(',', ':'))
    except ValueError:
        return value


def curate(root=ROOT):
    root = Path(root)
    if (root / 'data/annotations/current/manifest.json').exists():
        from .reconcile_guide import rebuild_combined
        return rebuild_combined(root)
    destination = root / 'data/combined'
    source_path = root / 'data/raw/zara/scraped_products.csv'
    handoffs = [root / 'data/annotations/submissions/shared/team_20261105',
                root / 'data/annotations/submissions/openai/openai-labeling-v2']
    source = read_csv(source_path)
    grouped = defaultdict(list)
    for handoff, annotator in zip(handoffs, ['human', 'ai']):
        for row in read_csv(handoff / 'labels.csv'):
            grouped[row['photo_id']].append({**row, 'label': canonical(row['label']),
                                             'annotator': annotator,
                                             'model': 'gpt-5.4-mini-2026-03-17' if annotator == 'ai' else '', 'reviewer': ''})
    if set(grouped) != {row['photo_id'] for row in source}:
        raise ValueError('Source photo IDs and the current deliveries differ.')
    overrides = {(row['photo_id'], row['feature']): row for row in read_csv(root / 'data/annotations/review_overrides.csv')}
    photos, products, metadata, attributes, regions, issues, changes = [], {}, [], [], [], [], []

    def issue(photo, feature, code, details):
        issues.append({'photo_id': photo, 'feature': feature, 'issue': code, 'details': details})

    def resolve(photo, feature, rows, annotator, model):
        values = {row['label'] for row in rows}
        label = next(iter(values)) if len(values) == 1 else 'unknown'
        status = 'verified' if rows and all(row['status'] == 'verified' for row in rows) else 'needs_review'
        if len(values) > 1:
            issue(photo, feature, 'conflicting_values', json.dumps(sorted(values)))
        if rows and all(row['status'] == 'rejected' for row in rows):
            status = 'rejected'
        result = {'photo_id': photo, 'feature': feature, 'label': label, 'status': status,
                  'annotator': annotator, 'model': model, 'reviewer': ''}
        override = overrides.get((photo, feature))
        if override:
            if label != override['label']:
                changes.append({'photo_id': photo, 'feature': feature, 'old_label': label,
                                'new_label': override['label'], 'reason': override['reason'], 'reviewer': override['reviewer']})
            result.update(label=override['label'], status=override['status'], reviewer=override['reviewer'])
        return result

    for original in source:
        photo = original['photo_id']
        rows = grouped[photo]
        annotator, model = rows[0]['annotator'], rows[0]['model']
        if len({row['annotator'] for row in rows}) != 1:
            raise ValueError(f'Overlapping annotation origins for {photo}.')
        by_feature = defaultdict(list)
        for row in rows:
            by_feature[row['feature']].append(row)
        key = (original['source'], original['product_id'])
        product = {name: value for name, value in original.items() if name not in {'photo_id', 'image_url', 'image_path'}}
        if key in products and product != products[key]:
            raise ValueError('Conflicting product metadata requires review before combining views.')
        products[key] = product
        resolved_product = {}
        for feature in sorted(PRODUCT_FEATURES):
            resolved = resolve(photo, feature, by_feature[feature], annotator, model)
            resolved_product[feature] = resolved
            metadata.append({'source': key[0], 'product_id': key[1],
                             **{name: value for name, value in resolved.items() if name != 'photo_id'}})
        kind = resolved_product['garment_type']['label']
        with Image.open(root / original['image_path']) as image:
            width, height = image.size
        info = {'photo_id': photo, 'source': key[0], 'product_id': key[1],
                'image_url': original['image_url'], 'image_path': original['image_path'],
                'width': width, 'height': height, 'target_bbox': 'null',
                'annotator': annotator, 'model': model}
        for feature in sorted(PHOTO_FEATURES):
            resolved = resolve(photo, feature, by_feature[feature], annotator, model)
            info[feature] = resolved['label']
            info[feature + '_status'] = resolved['status']
            info[feature + '_reviewer'] = resolved['reviewer']
        photos.append(info)

        for feature in VISUAL_FEATURES:
            selected = by_feature[feature]
            if feature == 'color':
                colors = defaultdict(list)
                for row in selected:
                    if row['label'].startswith('{'):
                        value = json.loads(row['label'])
                        colors[value['priority']].append(value['rgb'])
                label = json.dumps([{'priority': rank, 'rgb': [round(median(rgb[c] for rgb in samples)) for c in range(3)]}
                                    for rank, samples in sorted(colors.items())], separators=(',', ':')) if colors else 'unknown'
                resolved = resolve(photo, feature, [], annotator, model)
                resolved.update(label=label, status='verified' if selected and all(row['status'] == 'verified' for row in selected) else 'needs_review')
                if sorted(colors) != list(range(1, len(colors) + 1)):
                    resolved['status'] = 'needs_review'
                    issue(photo, feature, 'missing_color_priority', 'Rank 1, 2, 3 should be consecutive.')
                if any(len(samples) > 1 for samples in colors.values()):
                    resolved['status'] = 'needs_review'
                    issue(photo, feature, 'multiple_samples_per_priority', 'RGB medians form the image target; every original sample is preserved in regions.csv.')
                ranked = json.loads(label) if label.startswith('[') else []
                if any(sum((a-b)**2 for a,b in zip(left['rgb'], right['rgb'])) < 20**2
                       for i,left in enumerate(ranked) for right in ranked[i+1:]):
                    resolved['status'] = 'needs_review'
                    issue(photo, feature, 'similar_color_priorities', 'Distinct priorities may represent lighting/shading of the same color. Review visually.')
            else:
                resolved = resolve(photo, feature, selected, annotator, model)
                inapplicable = (kind in {'trousers', 'sweatpants'} and feature in UPPER_ONLY) or (
                    kind not in {'unknown', 'trousers', 'sweatpants'} and feature in LOWER_ONLY)
                if inapplicable and resolved['label'] != 'not_applicable':
                    changes.append({'photo_id': photo, 'feature': feature, 'old_label': resolved['label'],
                                    'new_label': 'not_applicable', 'reason': 'Feature applicability follows the product type.', 'reviewer': 'schema_rule'})
                    resolved.update(label='not_applicable', reviewer='schema_rule')
                if feature == 'fabric_appearance' and resolved['label'] == 'fleece_fuzzy' and annotator == 'human':
                    resolved['status'] = 'needs_review'
                    issue(photo, feature, 'outer_texture_needs_review', 'Team notes confuse cotton content and fuzzy texture; confirm visible exterior before using as verified evidence.')
            attributes.append(resolved)

        attribute_status = {row['feature']: row['status'] for row in attributes if row['photo_id'] == photo}
        seen_regions = set()
        for row in rows:
            coords = json.loads(row['coords'])
            if coords is None:
                continue
            validate_coords(coords)
            fingerprint = (row['feature'], row['label'], canonical(row['coords']))
            if fingerprint in seen_regions:
                continue
            seen_regions.add(fingerprint)
            region_id = hashlib.sha256((photo + repr(fingerprint)).encode()).hexdigest()[:16]
            region_row = {'region_id': region_id, **{field: row[field] for field in LABEL_FIELDS}, 'coords': canonical(row['coords'])}
            if attribute_status.get(row['feature']) == 'needs_review' and region_row['status'] == 'verified':
                region_row['status'] = 'needs_review'
            regions.append(region_row)
        if resolved_product['garment_type']['label'] != original['scraped_type']:
            issue(photo, 'garment_type', 'catalog_disagreement', 'Reviewed type differs from source category; inspect product before treating as verified.')

    # Recover unlabeled shapes preserved as notes by the earlier delivery exporter.
    prefix = 'Unassigned region preserved: '
    for handoff, annotator in zip(handoffs, ['human', 'ai']):
        manifest = json.loads((handoff / 'manifest.json').read_text(encoding='utf-8'))
        for review in manifest['reviews']:
            for note in review.get('notes', []):
                if not note.startswith(prefix):
                    continue
                value = json.loads(note[len(prefix):])
                coords = value['coords']
                validate_coords(coords)
                photo = review['photo_id']
                identifier = hashlib.sha256((photo + note).encode()).hexdigest()[:16]
                regions.append({'region_id': identifier, 'photo_id': photo, 'feature': 'unassigned',
                                'label': 'unknown', 'status': 'needs_review', 'annotator': annotator,
                                'model': '', 'reviewer': '', 'coords': json.dumps(coords, separators=(',', ':'))})
                issue(photo, 'unassigned', 'missing_region_feature', json.dumps(coords, separators=(',', ':')))

    # Product labels apply to every view of that product; never add another row per view.
    unique_metadata = {}
    for row in metadata:
        key = (row['source'], row['product_id'], row['feature'])
        if key in unique_metadata and row != unique_metadata[key]:
            raise ValueError('Conflicting product-level labels.')
        unique_metadata[key] = row
    assert len({(row['photo_id'], row['feature']) for row in attributes}) == len(attributes)
    write_csv(destination / 'products.csv', list(next(iter(products.values()))), list(products.values()))
    write_csv(destination / 'photos.csv', list(photos[0]), photos)
    write_csv(destination / 'product_labels.csv', list(metadata[0]), list(unique_metadata.values()))
    write_csv(destination / 'labels.csv', LABEL_FIELDS, attributes)
    write_csv(destination / 'regions.csv', ['region_id', *LABEL_FIELDS, 'coords'], regions)
    write_csv(destination / 'review_queue.csv', ['photo_id', 'feature', 'issue', 'details'], issues)
    write_csv(destination / 'corrections.csv', ['photo_id', 'feature', 'old_label', 'new_label', 'reason', 'reviewer'], changes)
    manifest = {'schema_version': 2, 'created_date': '2026-11-29', 'products': len(products), 'photos': len(photos),
                'visual_attribute_rows': len(attributes), 'product_label_rows': len(unique_metadata), 'regions': len(regions),
                'review_queue_rows': len(issues), 'corrections': len(changes),
                'photos_by_annotator': dict(Counter(row['annotator'] for row in photos)),
                'sources': [str(path.relative_to(root)).replace('\\', '/') for path in handoffs],
                'photo_metadata_review': 'data/annotations/review_overrides.csv',
                'legacy_pilot_snapshot': 'data/snapshots/pilot_v1',
                'presentation_values': VOCAB['presentation'],
                'image_view_values': VOCAB['image_view']}
    write_json(destination / 'manifest.json', manifest)
    print(json.dumps(manifest, indent=2))
    return manifest


if __name__ == '__main__':
    curate()
